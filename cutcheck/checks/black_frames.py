import re

from cutcheck.checks import finding
from cutcheck.ffmpeg import analyze

BLACK_RE = re.compile(r"black_start:\s*([\d.]+)\s+black_end:\s*([\d.]+)\s+black_duration:\s*([\d.]+)")
YAVG_RE = re.compile(r"YAVG=([\d.]+)")
MEAN_RE = re.compile(r"mean_volume:\s*(-?[\d.]+|-inf) dB")
FADE_STEPS = 3      # a fade darkens/brightens over several frames in a row; a hard cut or gap does it in one
SOUND_DB = -50.0    # a timeline gap renders silent; above this, the soundtrack is still playing under the black
HOLD_S = 1.0        # black this long with sound under it reads as a deliberate hold, not a missing clip


def parse(stderr: str) -> list[tuple[float, float]]:
    return [(float(s), float(e)) for s, e, _ in BLACK_RE.findall(stderr)]


def ramp(ys: list[float]) -> int:
    """Longest run of consecutive frames that each get brighter by a visible step."""
    best = run = 0
    for a, b in zip(ys, ys[1:]):
        run = run + 1 if b - a >= 1.5 else 0
        best = max(best, run)
    return best


def _luma(path: str, window: tuple[float, float]) -> list[float]:
    vf = "signalstats,metadata=print:key=lavfi.signalstats.YAVG"
    return [float(y) for y in YAVG_RE.findall(analyze(path, vf=vf, window=window))]


def _mean_db(path: str, window: tuple[float, float]) -> float:
    m = MEAN_RE.search(analyze(path, af="volumedetect", window=window))
    return float("-inf") if not m or m.group(1) == "-inf" else float(m.group(1))


def check(path: str, probe: dict, min_duration: float = 0.1, pixel_threshold: float = 0.10, picture_threshold: float = 0.98) -> list[dict]:
    stderr = analyze(path, vf=f"blackdetect=d={min_duration}:pix_th={pixel_threshold}:pic_th={picture_threshold}")
    frame = 1 / max(probe["fps"], 1)
    out = []
    for start, end in parse(stderr):
        dur = end - start
        # Black that opens or ends the video is a normal fade-in/out or slate, not a glitch.
        edge = max(2 * frame, 0.1)  # container duration and the last frame's end can differ slightly
        at_end = end >= probe["duration"] - edge and start > 0
        at_start = start <= edge
        evidence = {"duration_s": round(dur, 3)}
        if at_end or at_start:
            sev, note = "info", " at the end (likely an intended fade-out)" if at_end else " at the start (likely an intended fade-in)"
        elif ramp(_luma(path, (start - 0.25, 0.25 + frame))[::-1]) >= FADE_STEPS or ramp(_luma(path, (end - frame, 0.25 + frame))) >= FADE_STEPS:
            sev, note = "info", ", reached by a fade (likely an intended dip to black)"
        else:
            sound = None
            if probe.get("has_audio"):
                trim = min(0.05, dur / 4)  # stay clear of the neighbouring clips' audio
                sound = _mean_db(path, (start + trim, dur - 2 * trim))
                evidence["mean_volume_db"] = None if sound == float("-inf") else round(sound, 1)
            if sound is not None and sound > SOUND_DB and dur >= HOLD_S:
                sev, note = "warn", " with the soundtrack playing under it (may be a deliberate hold to black; check by eye)"
            else:
                sev, note = "error", ""
        out.append(finding("black_frames", sev, start, end, f"{dur:.2f}s of black{note}", **evidence))
    return out
