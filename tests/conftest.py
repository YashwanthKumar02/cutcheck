"""Synthetic fixture videos, each with one planted defect. 30 fps so 0.5 s = 15 frames exactly."""
import platform
import re
import shutil
import subprocess
from pathlib import Path

import pytest

FPS = 30
FRAME = 1 / FPS
DUR = 6
SRC = f"testsrc=size=640x360:rate={FPS}:duration={DUR}"
TONE = f"sine=frequency=440:sample_rate=48000:duration={DUR},volume=8dB"  # about -14 LUFS

# name -> (video filter on [0:v] producing [v], audio filter on [1:a] producing [a])
DEFECTS = {
    "clean": ("[0:v]null[v]", "[1:a]anull[a]"),
    "black": ("[0:v]drawbox=t=fill:c=black:enable='between(n,60,74)'[v]", "[1:a]anull[a]"),  # 2.0-2.5 s
    "black_fade": ("[0:v]split[x][y];[x]trim=0:2.5,fade=t=out:st=1.75:d=0.25[p];[y]trim=2.5:6,setpts=PTS-STARTPTS,fade=t=in:d=0.25[q];"
                   "[p][q]concat=n=2:v=1:a=0[v]", "[1:a]anull[a]"),  # fades to black at 2.0, back from 2.5
    "black_hold": ("[0:v]drawbox=t=fill:c=black:enable='between(n,60,104)'[v]", "[1:a]anull[a]"),  # 2.0-3.5 s, tone keeps playing
    "black_silent": ("[0:v]drawbox=t=fill:c=black:enable='between(n,60,104)'[v]", "[1:a]volume=enable='between(t,2,3.5)':volume=0[a]"),
    "flash": ("[0:v]drawbox=t=fill:c=red:enable='between(n,90,91)'[v]", "[1:a]anull[a]"),  # 2 frames at 3.0 s
    "silence": ("[0:v]null[v]", "[1:a]volume=enable='between(t,2,4)':volume=0[a]"),  # 2.0-4.0 s
    "loud": ("[0:v]null[v]", "[1:a]volume=6dB[a]"),
    "frozen": ("[0:v]split[x][y];[x][y]freezeframes=first=60:last=134:replace=60[v]", "[1:a]anull[a]"),  # 2.0-4.5 s
}

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not on PATH")


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], check=True)


def make(out: Path, vfilter: str, afilter: str, audio_in=("-f", "lavfi", "-i", TONE), extra_in=()):
    """Input 0 = testsrc, input 1 = audio, optional input 2 = extra video."""
    ffmpeg("-f", "lavfi", "-i", SRC, *audio_in, *extra_in, "-filter_complex", f"{vfilter};{afilter}", "-map", "[v]", "-map", "[a]",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", DUR, out)
    return out


@pytest.fixture(scope="session")
def fixture_dir(tmp_path_factory):
    return tmp_path_factory.mktemp("cut check fixtures")  # space in the path on purpose


@pytest.fixture(scope="session")
def videos(fixture_dir):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not on PATH")
    return {name: make(fixture_dir / f"{name}.mp4", v, a) for name, (v, a) in DEFECTS.items()}


def tts(text: str, out: Path) -> bool:
    """Synthesize speech to a wav with whatever the OS offers. Returns False if nothing is available."""
    if platform.system() == "Windows":
        ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              f"$s.SetOutputToWaveFile('{out}'); $s.Speak('{text}'); $s.Dispose()")
        return subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True).returncode == 0 and out.exists()
    if shutil.which("say"):
        aiff = out.with_suffix(".aiff")
        subprocess.run(["say", "-o", str(aiff), text], check=True)
        ffmpeg("-i", aiff, out)
        return True
    for exe in ("espeak-ng", "espeak"):
        if shutil.which(exe):
            subprocess.run([exe, "-w", str(out), text], check=True)
            return True
    return False


def speech_span(wav: Path) -> tuple[float, float]:
    """Ground truth for where the spoken word is, from silencedetect (independent of Whisper)."""
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(wav), "-af", "silencedetect=n=-40dB:d=0.15", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", err)]
    starts = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", err)]
    return ends[0], starts[-1]  # end of leading silence, start of trailing silence


@pytest.fixture(scope="session")
def midword(fixture_dir):
    """One spoken word with a hard video cut at its midpoint. Returns (path, cut_s, word)."""
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not on PATH")
    word = "Congratulations"
    raw = fixture_dir / "word.wav"
    if not tts(word, raw):
        pytest.skip("no TTS available (needs Windows SAPI, macOS say, or espeak)")
    audio = fixture_dir / "speech.wav"
    ffmpeg("-i", raw, "-af", f"aresample=48000,adelay=1000:all=1,apad,atrim=0:{DUR},volume=6dB", audio)
    start, end = speech_span(audio)
    cut_frame = round((start + end) / 2 * FPS)
    out = make(fixture_dir / "midword.mp4", f"[0:v][2:v]overlay=enable='gte(n,{cut_frame})'[v]", "[1:a]anull[a]",
               audio_in=("-i", audio), extra_in=("-f", "lavfi", "-i", f"testsrc2=size=640x360:rate={FPS}:duration={DUR}"))
    return out, cut_frame / FPS, word
