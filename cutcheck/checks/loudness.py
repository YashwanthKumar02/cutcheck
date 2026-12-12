import re

from cutcheck.checks import finding
from cutcheck.ffmpeg import analyze

# Integrated loudness targets per delivery profile: (target LUFS, tolerance LU).
TARGETS = {"reels": (-14.0, 2.0), "youtube": (-14.0, 2.0)}
MAX_TRUE_PEAK = -1.0
SUMMARY_I_RE = re.compile(r"Summary:.*?I:\s*(-?[\d.]+|-inf)\s*LUFS", re.S)
SUMMARY_PEAK_RE = re.compile(r"True peak:\s*Peak:\s*(-?[\d.]+|-inf)\s*dBFS", re.S)


def parse(stderr: str) -> tuple[float, float]:
    i, peak = SUMMARY_I_RE.search(stderr), SUMMARY_PEAK_RE.search(stderr)
    if not i or not peak:
        raise ValueError("could not find ebur128 summary in ffmpeg output")
    return float(i.group(1)), float(peak.group(1))


def check(path: str, probe: dict, profile: str = "reels") -> list[dict]:
    target, tol = TARGETS[profile]
    lufs, peak = parse(analyze(path, af="ebur128=peak=true"))
    end = probe["duration"]
    ev = {"integrated_lufs": lufs, "true_peak_dbtp": peak, "target_lufs": target, "tolerance_lu": tol}
    out = []
    if peak > MAX_TRUE_PEAK:
        out.append(finding("loudness", "error", 0, end, f"true peak {peak:.1f} dBTP is above {MAX_TRUE_PEAK} dBTP (will clip after encoding)", **ev))
    if abs(lufs - target) > tol:
        side = "loud" if lufs > target else "quiet"
        out.append(finding("loudness", "warn", 0, end, f"integrated loudness {lufs:.1f} LUFS is too {side} for {profile} (target {target} +/-{tol})", **ev))
    if not out:
        out.append(finding("loudness", "info", 0, end, f"{lufs:.1f} LUFS, true peak {peak:.1f} dBTP: within {profile} target", **ev))
    return out
