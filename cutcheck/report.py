"""Runs every check on one video and assembles report.json."""
import time

from cutcheck import cuts as cutmod
from cutcheck.checks import black_frames, caption_sync, dead_air, flash_frames, frozen_frames, loudness, mid_word_cut, pacing
from cutcheck.ffmpeg import FFmpegMissing
from cutcheck.probe import probe as run_probe

CHECKS = {
    "black_frames": "Black frames (ffmpeg blackdetect). Error: unintended black gap; remove it or extend a neighbouring clip over it. "
                    "A black run that ends the video is reported as info (fade-out).",
    "frozen_frames": "Frozen video (ffmpeg freezedetect, >=1 s). Warn: replace the stalled frames or trim the clip. "
                     "Freezes over 2 s with speech underneath are info (likely an intentional hold).",
    "flash_frames": "Shots shorter than 3 frames between two cuts. Error: delete the stray frames so the neighbouring shots meet. "
                    "Warn (3+ short shots in a row): likely flicker or strobe fooling scene detection; check by eye, don't auto-fix.",
    "dead_air": "Silence (-35 dB, >=0.7 s, ignoring the first/last 0.3 s). Warn: tighten the cut or add music/room tone.",
    "loudness": "Integrated loudness vs profile target (-14 LUFS +-2) and true peak. Warn: apply gain by the LUFS difference. "
                "Error: true peak above -1 dBTP; add a limiter.",
    "mid_word_cut": "Cuts that fall inside a spoken word. With a timeline (--timeline/timeline_path) words are read from the "
                    "source media at each clip edge: error (>=150 ms inside) means shift that clip's evidence.edge by evidence.shift_s. "
                    "Without a timeline, from the rendered audio: always warn (could be an intended L-cut); move to suggested_cut_s if the audio cuts too.",
    "caption_sync": "SRT checks: overlapping cues, cues under 0.7 s, lines over 42 chars, and cue text that matches under 50% of the "
                    "words heard at that time. Warn: retime or rewrite the cue. Info when no speech was heard under a cue (music can hide it).",
    "pacing": "Shot length stats and, for reels, whether a cut or caption lands in the first 3 s. Warn only on a reels shot over 8 s.",
}


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def score(errors: int, warnings: int) -> int:
    return max(0, 100 - 15 * errors - 5 * warnings)


def _covered(f: dict, by: list[dict], frac: float = 0.8) -> bool:
    span = f["end_s"] - f["start_s"]
    return any(min(f["end_s"], b["end_s"]) - max(f["start_s"], b["start_s"]) >= frac * span for b in by)


def run(video: str, captions: str | None = None, timeline: str | None = None, profile: str = "reels", media_dir: str | None = None) -> dict:
    timings, skipped, findings = {}, [], []

    def timed(name, fn, *args, **kw):
        t0 = time.perf_counter()
        try:
            return fn(*args, **kw)
        except FFmpegMissing:
            raise
        except Exception as e:  # one broken check shouldn't sink the whole report
            skipped.append({"check": name, "reason": f"failed: {type(e).__name__}: {e}"})
            return None
        finally:
            timings[name] = round((time.perf_counter() - t0) * 1000)

    t0 = time.perf_counter()
    p = run_probe(video)
    timings["probe"] = round((time.perf_counter() - t0) * 1000)

    words = []
    if p["has_audio"]:
        from cutcheck.whisper_words import transcribe
        words = timed("whisper_words", transcribe, video, duration=p["duration"]) or []
    cut_source = "timeline" if timeline else "scene_detect"
    cut_times = timed("cuts", cutmod.otio_cuts, timeline) if timeline else None
    if cut_times is None:  # no timeline, or it was unusable: a broken timeline must not silently disable cut checks
        cut_source = "scene_detect"
        cut_times = timed("cuts" if not timeline else "cuts_fallback", cutmod.detect_cuts, video) or []

    black = timed("black_frames", black_frames.check, video, p) or []
    frozen = [f for f in timed("frozen_frames", frozen_frames.check, video, p, words) or [] if not _covered(f, black)]
    findings += black + frozen
    findings += timed("flash_frames", flash_frames.check, p, cut_times) or []
    if p["has_audio"]:
        findings += timed("dead_air", dead_air.check, video, p) or []
        findings += timed("loudness", loudness.check, video, p, profile) or []
        edges = None
        if timeline and cut_source == "timeline":
            try:
                edges = cutmod.otio_clip_edges(timeline, media_dir)
            except (OSError, KeyError, IndexError, TypeError, ValueError) as e:
                skipped.append({"check": "mid_word_cut", "reason": f"source media unavailable ({e}); checked the rendered audio instead"})
        if edges:
            from cutcheck.whisper_words import quietest_point, transcribe
            findings += timed("mid_word_cut", mid_word_cut.check_source, edges,
                              lambda media, start, dur: transcribe(media, window=(start, dur)), refine=quietest_point) or []
        else:
            findings += timed("mid_word_cut", mid_word_cut.check, words, cut_times) or []
    else:
        skipped += [{"check": c, "reason": "skipped: no audio track"} for c in ("dead_air", "loudness", "mid_word_cut")]
    text_times = []
    if captions:
        findings += timed("caption_sync", caption_sync.check, captions, words, p["duration"]) or []
        text_times = [c["start"] for c in caption_sync.read_srt(captions)]
    else:
        skipped.append({"check": "caption_sync", "reason": "skipped: no captions (pass --captions file.srt)"})
    findings += timed("pacing", pacing.check, p, cut_times, profile, text_times) or []

    findings.sort(key=lambda f: (f["start_s"], f["check"]))
    errors = sum(f["severity"] == "error" for f in findings)
    warnings = sum(f["severity"] == "warn" for f in findings)
    return {"video": str(video), "probe": p, "profile": profile,
            "cuts": {"source": cut_source, "times_s": cut_times},
            "summary": {"errors": errors, "warnings": warnings, "score": score(errors, warnings)},
            "findings": findings, "skipped": skipped, "timings_ms": timings}


def timecode(t: float, fps: float) -> str:
    """mm:ss:ff where ff is the frame within the second (editors' timecode; a dot would read as decimal seconds)."""
    rate = max(round(fps), 1)
    secs, frames = divmod(round(t * fps), rate)
    return f"{secs // 60:02d}:{secs % 60:02d}:{frames:02d}"


def format_text(report: dict) -> str:
    fps = report["probe"]["fps"] or 30
    s = report["summary"]
    lines = [f"cutcheck  {report['video']}",
             f"score {s['score']}/100   {plural(s['errors'], 'error')}, {plural(s['warnings'], 'warning')}   (timecodes mm:ss:ff at {fps:g} fps)", ""]
    for f in report["findings"]:
        lines.append(f"{timecode(f['start_s'], fps)}  {f['severity'].upper():5}  {f['check']:<13}  {f['message']}")
    for sk in report["skipped"]:
        lines.append(f"{'':8}  SKIP   {sk['check']:<13}  {sk['reason']}")
    return "\n".join(lines)
