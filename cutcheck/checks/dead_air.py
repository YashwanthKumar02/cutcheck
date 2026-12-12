import re

from cutcheck.checks import finding
from cutcheck.ffmpeg import analyze

START_RE = re.compile(r"silence_start:\s*(-?[\d.]+)")
END_RE = re.compile(r"silence_end:\s*([\d.]+)")
EDGE_S = 0.3  # silence in the first/last 0.3 s is normal padding


def parse(stderr: str, duration: float) -> list[tuple[float, float]]:
    starts = [max(0.0, float(s)) for s in START_RE.findall(stderr)]
    ends = [float(e) for e in END_RE.findall(stderr)]
    ends += [duration] * (len(starts) - len(ends))  # silence running to the end has no silence_end line
    return list(zip(starts, ends))


def check(path: str, probe: dict, noise_db: float = -35, min_duration: float = 0.7) -> list[dict]:
    duration = probe["duration"]
    stderr = analyze(path, af=f"silencedetect=n={noise_db}dB:d={min_duration}")
    out = []
    for start, end in parse(stderr, duration):
        start, end = max(start, EDGE_S), min(end, duration - EDGE_S)
        if end - start >= min_duration:
            out.append(finding("dead_air", "warn", start, end,
                               f"{end - start:.2f}s of silence (below {noise_db} dB)", duration_s=round(end - start, 3)))
    return out
