from cutcheck.checks import finding

# Measured in eval/mid_word_bench.py: Whisper boundaries (after offset correction) are within ~80 ms most of the time.
MARGIN_S = 0.08  # closer to a word edge than this is treated as "on the boundary"
ERROR_S = 0.15   # this deep inside a word is an error; between MARGIN_S and ERROR_S it's a warning (may be timing noise)


def check(words: list[dict], cuts: list[float], margin: float = MARGIN_S) -> list[dict]:
    out = []
    for cut in cuts:
        for w in words:
            if w["start"] + margin < cut < w["end"] - margin:
                boundary = min((w["start"], w["end"]), key=lambda b: abs(b - cut))
                depth = abs(boundary - cut)
                out.append(finding("mid_word_cut", "error" if depth >= ERROR_S else "warn", cut, cut,
                                   f"cut at {cut:.3f}s is {depth * 1000:.0f} ms inside the word '{w['word']}' ({w['start']:.2f}-{w['end']:.2f}s); "
                                   f"move the cut to the word boundary at {boundary:.3f}s",
                                   word=w["word"], word_start=w["start"], word_end=w["end"], depth_ms=round(depth * 1000), suggested_cut_s=boundary))
                break
    return out
