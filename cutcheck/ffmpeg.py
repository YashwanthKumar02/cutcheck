"""Thin subprocess wrappers around ffmpeg/ffprobe. Arguments are passed as lists, so paths with spaces are safe."""
import json
import shutil
import subprocess


class FFmpegMissing(RuntimeError):
    pass


def _bin(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise FFmpegMissing(f"{name} not found on PATH. Install ffmpeg (winget install Gyan.FFmpeg / brew install ffmpeg).")
    return path


def _window(window: tuple[float, float] | None) -> list[str]:
    """Input options that decode only (start_s, duration_s) of the file."""
    return ["-ss", f"{max(window[0], 0):.3f}", "-t", f"{window[1]:.3f}"] if window else []


def analyze(path: str, *, vf: str | None = None, af: str | None = None, window: tuple[float, float] | None = None) -> str:
    """Decode `path` through a filter, discard output, return stderr (where detect filters log)."""
    args = [_bin("ffmpeg"), "-hide_banner", "-nostats", *_window(window), "-i", str(path)]
    args += ["-vf", vf, "-an"] if vf else ["-af", af, "-vn"]
    proc = subprocess.run(args + ["-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed on {path}:\n{proc.stderr[-2000:]}")
    return proc.stderr


def ffprobe_json(path: str) -> dict:
    args = [_bin("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)]
    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe could not read {path}: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def pcm16k(path: str, window: tuple[float, float] | None = None) -> bytes:
    """Decode the audio track to 16 kHz mono float32 PCM, the input Whisper expects."""
    args = [_bin("ffmpeg"), "-hide_banner", "-loglevel", "error", *_window(window), "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
    proc = subprocess.run(args, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg could not decode audio from {path}: {proc.stderr.decode(errors='replace')[-1000:]}")
    return proc.stdout
