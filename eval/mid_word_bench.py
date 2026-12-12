"""Benchmark mid_word_cut on speech with exact word boundaries (Windows SAPI only).

Each word is synthesized alone, silence-trimmed, and concatenated with no gap, so boundaries are known exactly and
there are no pauses for snapping to help. For each word: one cut at its midpoint (should be flagged) and one at its
start boundary (should not). Synthetic, single voice, no coarticulation: an approximation of real speech.

    uv run python eval/mid_word_bench.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from cutcheck.checks import mid_word_cut
from cutcheck.whisper_words import transcribe

SENTENCES = [
    "yesterday the production team delivered seventeen beautiful interviews about sustainable agriculture and international cooperation",
    "honestly our editors spend hours fixing awkward transitions unexpected silences and captions that drift away from the conversation",
    "welcome back everybody today we are reviewing the newest camera stabilization features and comparing battery performance outdoors",
    "remember to subscribe because next week our cinematographer explains lighting techniques for documentary filmmaking on tiny budgets",
]
TRIM = "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,aresample=48000"


def build(sentence: str, d: Path, name: str) -> tuple[Path, list[tuple[str, float, float]]]:
    parts, spans, t = [], [], 0.5
    for i, w in enumerate(sentence.split()):
        raw, trim = d / f"{name}_{i}r.wav", d / f"{name}_{i}.wav"
        ps = f"Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.SetOutputToWaveFile('{raw}'); $s.Speak('{w}'); $s.Dispose()"
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(raw), "-af", TRIM, str(trim)], check=True)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(trim)],
                                   capture_output=True, text=True).stdout)
        spans.append((w, t, t + dur))
        t += dur
        parts.append(trim)
    lst = d / f"{name}.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts))
    out = d / f"{name}.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-af", "adelay=500:all=1,apad=pad_dur=0.5", str(out)], check=True)
    return out, spans


def main() -> None:
    if sys.platform != "win32":
        sys.exit("needs Windows SAPI")
    model = sys.argv[1] if len(sys.argv) > 1 else "base"
    caught = errors = fa = fa_err = n_mid = n_edge = 0
    with tempfile.TemporaryDirectory() as tmp:
        for i, s in enumerate(SENTENCES):
            wav, spans = build(s, Path(tmp), f"s{i}")
            words = transcribe(str(wav), model=model)
            mids = [mid_word_cut.check(words, [(a + b) / 2]) for _, a, b in spans]
            edges = [mid_word_cut.check(words, [a]) for _, a, b in spans[1:]]
            caught += sum(bool(f) for f in mids)
            errors += sum(bool(f) and f[0]["severity"] == "error" for f in mids)
            fa += sum(bool(f) for f in edges)
            fa_err += sum(bool(f) and f[0]["severity"] == "error" for f in edges)
            n_mid, n_edge = n_mid + len(mids), n_edge + len(edges)
    print(f"model {model}: mid-word cuts flagged {caught}/{n_mid} (as error {errors}/{n_mid}); "
          f"clean boundary cuts flagged {fa}/{n_edge} (as error {fa_err}/{n_edge})")


if __name__ == "__main__":
    main()
