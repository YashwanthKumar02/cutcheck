"""Cut times, from an OpenTimelineIO JSON file if given, otherwise from scene detection on the video."""
import json
import re

from cutcheck.ffmpeg import analyze

PTS_RE = re.compile(r"\bn:\s*\d+\s+pts:\s*\d+\s+pts_time:([\d.]+)")


def parse_showinfo(stderr: str) -> list[float]:
    return [float(t) for t in PTS_RE.findall(stderr)]


def detect_cuts(path: str, threshold: float = 0.3) -> list[float]:
    # shortcut: hard cuts only; soft dissolves and slow fades stay under the scene threshold and are missed.
    times = parse_showinfo(analyze(path, vf=f"select='gt(scene,{threshold})',showinfo"))
    return [t for t in times if t >= 0.1]  # the scene score misfires on the first frames of noisy/moving footage


def _seconds(rt: dict) -> float:
    return rt["value"] / rt["rate"]


def otio_cuts(timeline_path: str) -> list[float]:
    """Cut points on the first video track of an OTIO .otio/.json file, parsed without the opentimelineio package."""
    with open(timeline_path, encoding="utf-8") as f:
        tl = json.load(f)
    try:
        tracks = tl["tracks"]["children"]
        track = next((t for t in tracks if t.get("kind") == "Video"), tracks[0])
        t, cuts = 0.0, []
        for item in track["children"]:
            if item.get("OTIO_SCHEMA", "").startswith("Transition"):
                continue  # transitions overlap neighbours and don't advance the record time
            if t > 0:
                cuts.append(round(t, 4))
            t += _seconds(item["source_range"]["duration"])
    except (KeyError, IndexError, TypeError, AttributeError, ZeroDivisionError) as e:
        raise ValueError(f"not a usable OTIO timeline (need tracks > children > source_range.duration): {type(e).__name__} {e}") from e
    return cuts
