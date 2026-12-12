"""Cut times, from an OpenTimelineIO JSON file if given, otherwise from scene detection on the video."""
import json
import re
from pathlib import Path
from urllib.parse import unquote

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


def otio_clip_edges(timeline_path: str, media_dir: str | None = None) -> list[dict]:
    """Every clip on the first video track with its record and source in/out points and resolved media path.
    Raises FileNotFoundError if a clip's media can't be found (relative URLs resolve against media_dir or the timeline's folder)."""
    with open(timeline_path, encoding="utf-8") as f:
        tl = json.load(f)
    base = Path(media_dir) if media_dir else Path(timeline_path).parent
    tracks = tl["tracks"]["children"]
    track = next((t for t in tracks if t.get("kind") == "Video"), tracks[0])
    t, out = 0.0, []
    for i, item in enumerate(track["children"]):
        schema = item.get("OTIO_SCHEMA", "")
        if schema.startswith("Transition"):
            continue
        dur = _seconds(item["source_range"]["duration"])
        if schema.startswith("Clip"):
            url = unquote(item["media_reference"]["target_url"].removeprefix("file://"))
            media = Path(url) if Path(url).is_absolute() else base / url
            if not media.is_file():
                raise FileNotFoundError(f"clip '{item.get('name', i)}' media not found: {media}")
            src = _seconds(item["source_range"]["start_time"])
            out.append({"index": i, "name": item.get("name", f"clip {i}"), "media": str(media),
                        "record_in": t, "record_out": t + dur, "source_in": src, "source_out": src + dur})
        t += dur
    return out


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
