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
        # Black that opens or ends the video is a normal fade-in/out or slate, not a glitch.
        edge = max(2 / max(probe["fps"], 1), 0.1)  # container duration and the last frame's end can differ slightly
        at_end = end >= probe["duration"] - edge and start > 0
        at_start = start <= edge
        note = " at the end (likely an intended fade-out)" if at_end else " at the start (likely an intended fade-in)" if at_start else ""
        out.append(finding("black_frames", "info" if at_end or at_start else "error", start, end,
                           f"{end - start:.2f}s of black{note}", duration_s=round(end - start, 3)))
    return out
