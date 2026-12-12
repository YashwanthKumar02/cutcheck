from statistics import median

from cutcheck.checks import finding

HOOK_S = 3.0
MAX_SHOT_S = {"reels": 8.0}  # youtube has no hard limit


def check(probe: dict, cuts: list[float], profile: str = "reels", text_times: list[float] = ()) -> list[dict]:
    dur = probe["duration"]
    bounds = [0.0, *sorted(c for c in cuts if 0 < c < dur), dur]
    shots = [b - a for a, b in zip(bounds, bounds[1:])]
    longest = max(range(len(shots)), key=shots.__getitem__)
    stats = {"shots": len(shots), "avg_shot_s": round(sum(shots) / len(shots), 2), "median_shot_s": round(median(shots), 2),
             "longest_shot_s": round(shots[longest], 2), "longest_shot_start_s": round(bounds[longest], 2)}
    out = [finding("pacing", "info", 0, dur, f"{stats['shots']} shots, avg {stats['avg_shot_s']}s, median {stats['median_shot_s']}s, "
                   f"longest {stats['longest_shot_s']}s at {stats['longest_shot_start_s']}s", **stats)]
    if profile == "reels":
        hook = [t for t in [*bounds[1:-1], *text_times] if t <= HOOK_S]
        out.append(finding("pacing", "info", 0, min(HOOK_S, dur),
                           f"hook: {'a cut or caption' if hook else 'no cut or caption'} in the first {HOOK_S:.0f}s",
                           hook=bool(hook), first_event_s=round(min(hook), 2) if hook else None))
    limit = MAX_SHOT_S.get(profile)
    for a, length in zip(bounds, shots):
        if limit and length > limit:
            out.append(finding("pacing", "warn", a, a + length, f"{length:.1f}s shot (over {limit:.0f}s for {profile}); consider a cut or B-roll",
                               shot_s=round(length, 2)))
    return out
