import re
from difflib import SequenceMatcher

from cutcheck.checks import finding

TIME_RE = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")
MIN_CUE_S, MAX_LINE_CHARS, MIN_OVERLAP, WINDOW_PAD_S = 0.7, 42, 0.5, 0.3


def _norm(text: str) -> list[str]:
    return re.findall(r"[\w']+", text.lower())


def parse_srt(text: str) -> list[dict]:
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()):
        lines = block.strip().split("\n")
        for i, line in enumerate(lines):
            if m := TIME_RE.search(line):
                h1, m1, s1, ms1, h2, m2, s2, ms2 = map(int, m.groups())
                cues.append({"start": h1 * 3600 + m1 * 60 + s1 + ms1 / 1000, "end": h2 * 3600 + m2 * 60 + s2 + ms2 / 1000,
                             "lines": [l for l in lines[i + 1:] if l.strip()]})
                break
    return cues


def read_srt(path: str) -> list[dict]:
    raw = open(path, "rb").read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")  # older SRT exports are often Windows-1252
    return parse_srt(text)


def word_overlap(caption: str, heard: list[str]) -> float:
    words = _norm(caption)
    if not words:
        return 1.0
    hits = sum(any(SequenceMatcher(None, w, h).ratio() >= 0.8 for h in heard) for w in words)
    return hits / len(words)


def check(srt_path: str, words: list[dict], duration: float | None = None) -> list[dict]:
    cues = read_srt(srt_path)
    if not cues:
        return [finding("caption_sync", "warn", 0, 0, "no SRT cues found in the captions file (empty, or not SRT format)")]
    out, prev_end = [], None
    for n, c in enumerate(cues, 1):
        s, e, text = c["start"], c["end"], " ".join(c["lines"])
        if prev_end is not None and s < prev_end:
            out.append(finding("caption_sync", "warn", s, prev_end, f"cue {n} starts {prev_end - s:.2f}s before cue {n - 1} ends (overlap)", cue=n))
        prev_end = max(prev_end or 0, e)
        if e <= s:
            out.append(finding("caption_sync", "warn", s, s, f"cue {n} ends ({e:.2f}s) before it starts ({s:.2f}s)", cue=n))
            continue
        if duration and s >= duration:
            out.append(finding("caption_sync", "warn", s, e, f"cue {n} starts at {s:.2f}s, after the video ends ({duration:.2f}s)", cue=n))
            continue
        if e - s < MIN_CUE_S:
            out.append(finding("caption_sync", "warn", s, e, f"cue {n} is on screen for {e - s:.2f}s (under {MIN_CUE_S}s, too short to read)", cue=n))
        for line in c["lines"]:
            if len(line) > MAX_LINE_CHARS:
                out.append(finding("caption_sync", "warn", s, e, f"cue {n} has a {len(line)}-char line (max {MAX_LINE_CHARS})", cue=n, line=line))
        if words:  # without any transcript we can't judge text sync, so don't flag every cue
            heard = [h for w in words if w["start"] < e + WINDOW_PAD_S and w["end"] > s - WINDOW_PAD_S for h in _norm(w["word"])]
            ratio = word_overlap(text, heard)
            if not heard:  # Whisper drops speech under loud music/effects, so silence here proves little
                out.append(finding("caption_sync", "info", s, e, f"cue {n}: no speech detected under it (music or effects may hide it); check by ear",
                                   cue=n, caption=text))
            elif ratio < MIN_OVERLAP:
                out.append(finding("caption_sync", "warn", s, e,
                                   f"cue {n} text matches only {ratio:.0%} of the speech heard at that time (out of sync or wrong text)",
                                   cue=n, caption=text, heard=" ".join(heard)))
    return out
