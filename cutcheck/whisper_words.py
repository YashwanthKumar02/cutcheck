"""Word-level timestamps from faster-whisper (CPU, int8), with word edges snapped to measured pauses."""
import os
from functools import lru_cache

from cutcheck.checks.dead_air import parse as parse_silences
from cutcheck.ffmpeg import analyze, pcm16k

DEFAULT_MODEL = os.environ.get("CUTCHECK_WHISPER_MODEL", "base")
MAX_EXTEND_S = 0.6
# Whisper places word boundaries early: measured mean -150 ms (sd ~85 ms) on gapless synthetic speech, held-out
# sentences agreed. See eval/mid_word_bench.py. shortcut: tuned on one TTS voice, re-measure on real exports.
OFFSET_S = 0.15


@lru_cache(maxsize=2)
def _model(name: str):
    from faster_whisper import WhisperModel  # slow import; only pay for it when a speech check runs
    try:
        return WhisperModel(name, device="cpu", compute_type="int8", local_files_only=True)
    except Exception:  # not cached yet: download once
        return WhisperModel(name, device="cpu", compute_type="int8")


def snap_to_pauses(words: list[dict], pauses: list[tuple[float, float]]) -> list[dict]:
    """Whisper word edges next to a pause are often off by 0.2-0.5 s. Where a measured pause exists, trust it:
    a start inside a pause moves to the pause end; an end moves to the next pause start (if no other word is between)."""
    out = []
    for i, w in enumerate(words):
        start, end = w["start"], w["end"]
        start = next((e for s, e in pauses if s <= start < e and e < end), start)
        next_word = words[i + 1]["start"] if i + 1 < len(words) else float("inf")
        nxt = min((s for s, _ in pauses if s > start), default=None)
        if nxt is not None and nxt <= next_word and abs(nxt - end) <= MAX_EXTEND_S:
            end = nxt
        out.append({**w, "start": round(start, 3), "end": round(end, 3)})
    return out


def transcribe(path: str, model: str = DEFAULT_MODEL, duration: float | None = None,
               window: tuple[float, float] | None = None) -> list[dict]:
    """Words with start/end in seconds of the file. With window=(start_s, duration_s), only that span is transcribed."""
    import numpy as np

    # Decode with our ffmpeg rather than faster-whisper's PyAV path (version-fragile).
    audio = np.frombuffer(pcm16k(path, window), dtype=np.float32)
    # vad_filter drops non-speech so Whisper doesn't hallucinate words over music or tones.
    segments, _ = _model(model).transcribe(audio, word_timestamps=True, vad_filter=True, temperature=0.0)  # no random fallback: same input, same findings
    words = [{"word": w.word.strip(), "start": float(w.start) + OFFSET_S, "end": float(w.end) + OFFSET_S,
              "probability": round(float(w.probability), 3)}
             for seg in segments for w in seg.words or []]
    if not words:
        return []
    pauses = parse_silences(analyze(path, af="silencedetect=n=-40dB:d=0.15", window=window), len(audio) / 16000 if window else duration or len(audio) / 16000)
    shift = max(window[0], 0) if window else 0.0
    return [{**w, "start": round(w["start"] + shift, 3), "end": round(w["end"] + shift, 3)} for w in snap_to_pauses(words, pauses)]


def quietest_point(path: str, t: float, radius: float = 0.15) -> float:
    """The quietest 30 ms within +/-radius of t. In continuous speech the true word boundary is an energy dip;
    Whisper's boundary estimate can miss it by ~100 ms (measured on Tears of Steel: 'awesome' ended 120 ms later)."""
    import numpy as np

    start = max(t - radius, 0.0)
    a = np.frombuffer(pcm16k(path, (start, 2 * radius)), dtype=np.float32)
    frame = 160  # 10 ms at 16 kHz
    energy = np.array([np.mean(a[i:i + frame] ** 2) for i in range(0, len(a) - frame, frame)])
    if len(energy) < 3:
        return t
    smooth = np.convolve(energy, np.ones(3) / 3, mode="same")
    return round(start + (int(np.argmin(smooth[1:-1])) + 1.5) * 0.01, 3)
