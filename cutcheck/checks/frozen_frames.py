import re

from cutcheck.checks import finding
from cutcheck.ffmpeg import analyze

START_RE = re.compile(r"freeze_start:\s*([\d.]+)")
END_RE = re.compile(r"freeze_end:\s*([\d.]+)")
HOLD_S = 2.0  # a freeze this long over speech is probably an intentional hold


def parse(stderr: str, duration: float) -> list[tuple[float, float]]:
    starts = [float(s) for s in START_RE.findall(stderr)]
    ends = [float(e) for e in END_RE.findall(stderr)]
    ends += [duration] * (len(starts) - len(ends))
    return list(zip(starts, ends))


def check(path: str, probe: dict, words: list[dict] | None = None, min_duration: float = 1.0, noise_db: float = -60) -> list[dict]:
    stderr = analyze(path, vf=f"freezedetect=n={noise_db}dB:d={min_duration}")
    out = []
    for start, end in parse(stderr, probe["duration"]):
        spoken = [w["word"] for w in words or [] if w["start"] < end and w["end"] > start]
        if end - start > HOLD_S and spoken:
            out.append(finding("frozen_frames", "info", start, end,
                               f"{end - start:.2f}s still image over speech; likely an intentional hold", words=spoken[:10]))
        else:
            out.append(finding("frozen_frames", "warn", start, end,
                               f"{end - start:.2f}s of frozen video", duration_s=round(end - start, 3)))
    return out
