import re

from cutcheck.checks import finding
from cutcheck.ffmpeg import analyze

BLACK_RE = re.compile(r"black_start:\s*([\d.]+)\s+black_end:\s*([\d.]+)\s+black_duration:\s*([\d.]+)")


def parse(stderr: str) -> list[tuple[float, float]]:
    return [(float(s), float(e)) for s, e, _ in BLACK_RE.findall(stderr)]


def check(path: str, probe: dict, min_duration: float = 0.1, pixel_threshold: float = 0.10, picture_threshold: float = 0.98) -> list[dict]:
    stderr = analyze(path, vf=f"blackdetect=d={min_duration}:pix_th={pixel_threshold}:pic_th={picture_threshold}")
    out = []
    for start, end in parse(stderr):
        # A fade to black at the very end is a normal ending, not a glitch.
        at_end = end >= probe["duration"] - 1 / max(probe["fps"], 1) and start > 0
        out.append(finding("black_frames", "info" if at_end else "error", start, end,
                           f"{end - start:.2f}s of black{' at the end (likely an intended fade-out)' if at_end else ''}",
                           duration_s=round(end - start, 3)))
    return out
