from fractions import Fraction

from cutcheck.ffmpeg import ffprobe_json


def probe(path: str) -> dict:
    data = ffprobe_json(path)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if video is None:
        raise ValueError(f"{path} has no video stream")
    # avg_frame_rate is "0/0" for some streams; fall back to r_frame_rate.
    rates = [video.get(k, "0/1") for k in ("avg_frame_rate", "r_frame_rate")]
    fps = next((float(Fraction(r)) for r in rates if r not in ("0/0", "0/1")), 0.0)
    return {
        "duration": float(data.get("format", {}).get("duration") or video.get("duration") or 0),
        "fps": round(fps, 3),
        "width": video.get("width"),
        "height": video.get("height"),
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
    }
