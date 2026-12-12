from cutcheck.checks import finding

# Measured in eval/mid_word_bench.py: Whisper boundaries (after offset correction) are within ~80 ms most of the time.
MARGIN_S = 0.08  # closer to a word edge than this is treated as "on the boundary"
ERROR_S = 0.15   # this deep inside a word is an error; between MARGIN_S and ERROR_S it's a warning (may be timing noise)


MAX_WORD_S = 1.5  # longer "words" are Whisper timestamp failures (seen: a 4 s "don't" under action music)


def check(words: list[dict], cuts: list[float], margin: float = MARGIN_S) -> list[dict]:
    """Rendered-video variant. A picture cut inside a word may be an intended L-cut (dialogue carries over the cut),
    which the rendered file can't tell apart from a hard cut, so this caps at warn. check_source can say error."""
    out = []
    for cut in cuts:
        for w in words:
            if w["end"] - w["start"] <= MAX_WORD_S and w["start"] + margin < cut < w["end"] - margin:
                boundary = min((w["start"], w["end"]), key=lambda b: abs(b - cut))
                depth = abs(boundary - cut)
                out.append(finding("mid_word_cut", "warn", cut, cut,
                                   f"picture cut at {cut:.3f}s is {depth * 1000:.0f} ms inside the word '{w['word']}' ({w['start']:.2f}-{w['end']:.2f}s); "
                                   f"if the audio cuts here too, move the cut to the word boundary at {boundary:.3f}s "
                                   "(pass the timeline to check against the source)",
                                   method="render", word=w["word"], word_start=w["start"], word_end=w["end"], depth_ms=round(depth * 1000),
                                   suggested_cut_s=boundary))
                break
    return out


def check_source(edges: list[dict], transcribe_window, margin: float = MARGIN_S, refine=None) -> list[dict]:
    """Timeline-aware variant: look for words straddling each clip's in/out point in the *source* media, where the word
    is still whole. transcribe_window(media, start_s, dur_s) -> words with source times; refine(media, t) -> a better
    boundary time near t (e.g. the nearest energy dip)."""
    cache, out = {}, []
    for e in edges:
        for edge, point, record in (("out", e["source_out"], e["record_out"]), ("in", e["source_in"], e["record_in"])):
            key = (e["media"], round(point, 2))
            if key not in cache:
                cache[key] = transcribe_window(e["media"], point - 2.0, 3.5)
            w = next((w for w in cache[key] if w["start"] + margin < point < w["end"] - margin), None)
            if not w:
                continue
            boundary = min((w["start"], w["end"]), key=lambda b: abs(b - point))
            if refine:
                boundary = refine(e["media"], boundary)
            shift = boundary - point
            depth = abs(shift)
            if depth <= margin:  # after refinement the cut already sits on the boundary
                continue
            verb = "ends" if edge == "out" else "starts"
            out.append(finding("mid_word_cut", "error" if depth >= ERROR_S else "warn", record, record,
                               f"clip '{e['name']}' {verb} {depth * 1000:.0f} ms inside the word '{w['word']}' in its source; "
                               f"move its {edge} point by {shift * 1000:+.0f} ms to the word boundary",
                               method="source", clip=e["name"], clip_index=e["index"], edge=edge, shift_s=round(shift, 3),
                               word=w["word"], word_start=w["start"], word_end=w["end"], depth_ms=round(depth * 1000),
                               suggested_cut_s=round(record + shift, 3) if edge == "out" else record))
    return out
