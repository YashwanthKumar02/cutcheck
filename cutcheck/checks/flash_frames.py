from cutcheck.checks import finding

MIN_FRAMES = 3
STORM_SHOTS = 3  # this many short shots in a row is flicker/strobe/fast motion fooling scene detection, not a flash frame


def check(probe: dict, cuts: list[float], min_frames: int = MIN_FRAMES) -> list[dict]:
    fps, cuts = probe["fps"], sorted(cuts)
    short = [(a, b, round((b - a) * fps)) for a, b in zip(cuts, cuts[1:]) if 0 < round((b - a) * fps) < min_frames]
    runs = []  # group short shots that touch each other
    for shot in short:
        if runs and abs(runs[-1][-1][1] - shot[0]) < 1e-6:
            runs[-1].append(shot)
        else:
            runs.append([shot])
    out = []
    for run in runs:
        if len(run) >= STORM_SHOTS:
            out.append(finding("flash_frames", "warn", run[0][0], run[-1][1],
                               f"{len(run)} very short shots in a row: flicker, strobe or fast motion (scene detection is unreliable here); "
                               "check by eye", shots=len(run)))
            continue
        for a, b, frames in run:
            out.append(finding("flash_frames", "error", a, b,
                               f"{frames}-frame shot between cuts at {a:.3f}s and {b:.3f}s (flash frame)", frames=frames))
    return out
