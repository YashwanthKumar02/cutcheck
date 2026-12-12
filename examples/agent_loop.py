"""A scripted editing agent: render an OTIO timeline, verify it with cutcheck, apply the suggested fixes, repeat.

It is deliberately not an LLM. The point is that cutcheck's findings carry enough evidence (times, suggested cut
points, measured loudness) for a plain program to fix the timeline. An LLM agent would do the same through the
MCP tool `verify_edit`.

    uv run python examples/agent_loop.py examples/botched_edit.otio --source tears_of_steel_720p.mov --out demo_out
"""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

from cutcheck.report import run

MAX_ROUNDS = 5


def secs(t: dict) -> float:
    return t["value"] / t["rate"]


def items(tl: dict) -> list[dict]:
    return tl["tracks"]["children"][0]["children"]


def spans(tl: dict) -> list[tuple[dict, float, float]]:
    """(item, record_start, record_end) for every item on the video track."""
    t, out = 0.0, []
    for it in items(tl):
        d = secs(it["source_range"]["duration"])
        out.append((it, t, t + d))
        t += d
    return out


def render(tl: dict, source: Path, out: Path) -> None:
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                       "-of", "json", str(source)], capture_output=True, text=True, check=True).stdout)["streams"][0]
    w, h, fps = probe["width"], probe["height"], tl["metadata"]["fps"]
    norm_v, norm_a = f"fps={fps},scale={w}:{h},setsar=1,format=yuv420p", "aformat=sample_rates=48000:channel_layouts=stereo"
    graph, labels = [], ""
    for i, (it, _, _) in enumerate(spans(tl)):
        d = secs(it["source_range"]["duration"])
        if it["OTIO_SCHEMA"].startswith("Gap"):
            graph += [f"color=c=black:s={w}x{h}:r={fps}:d={d},{norm_v}[v{i}]", f"anullsrc=r=48000:cl=stereo,atrim=duration={d}[a{i}]"]
        else:
            s = secs(it["source_range"]["start_time"])
            graph += [f"[0:v]trim=start={s}:duration={d},setpts=PTS-STARTPTS,{norm_v}[v{i}]",
                      f"[0:a]atrim=start={s}:duration={d},asetpts=PTS-STARTPTS,{norm_a}[a{i}]"]
        labels += f"[v{i}][a{i}]"
    master = tl["metadata"].get("master", {})
    audio = f"volume={master.get('gain_db', 0)}dB"
    if master.get("loudnorm"):
        audio += f",loudnorm=I={master['loudnorm']}:TP=-1.5:LRA=11,aresample=48000"
    graph.append(f"{labels}concat=n={len(items(tl))}:v=1:a=1[v][acat];[acat]{audio}[a]")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source), "-filter_complex", ";".join(graph),
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)], check=True)


def near(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def fix(tl: dict, report: dict) -> list[str]:
    """Apply one fix per error finding. Returns a log of what was changed."""
    tol = 1.5 / tl["metadata"]["fps"]
    rate = tl["metadata"]["fps"]
    current = spans(tl)
    drop, log = [], []
    for f in (f for f in report["findings"] if f["severity"] == "error"):
        check, start, end = f["check"], f["start_s"], f["end_s"]
        if check == "black_frames":
            gaps = [it for it, a, b in current if it["OTIO_SCHEMA"].startswith("Gap") and a < end and b > start]
            drop += gaps
            log += [f"black_frames: removed {secs(g['source_range']['duration']):.2f}s gap at {start:.2f}s" for g in gaps]
        elif check == "flash_frames":
            stray = [it for it, a, b in current if near(a, start, tol) and near(b, end, tol)]
            drop += stray
            log += [f"flash_frames: removed {round(secs(s['source_range']['duration']) * rate)}-frame clip '{s['name']}' at {start:.2f}s" for s in stray]
        elif check == "mid_word_cut" and f["evidence"].get("method") == "source":
            ev = f["evidence"]
            it = items(tl)[ev["clip_index"]]
            frames = round(ev["shift_s"] * rate)
            if ev["edge"] == "out":
                it["source_range"]["duration"]["value"] += frames
            else:
                it["source_range"]["start_time"]["value"] += frames
                it["source_range"]["duration"]["value"] -= frames
            log.append(f"mid_word_cut: moved the {ev['edge']} point of '{it['name']}' by {frames:+d} frames "
                       f"so the word '{ev['word']}' is {'kept whole' if (frames > 0) == (ev['edge'] == 'out') else 'cut out cleanly'}")
        elif check == "mid_word_cut":
            target = f["evidence"]["suggested_cut_s"]
            before = next((it for it, a, b in current if near(b, start, tol) and not it["OTIO_SCHEMA"].startswith("Gap")), None)
            if before:  # slide the cut: lengthen or shorten the outgoing clip so it ends on the word boundary
                frames = round((target - start) * rate)
                before["source_range"]["duration"]["value"] += frames
                log.append(f"mid_word_cut: moved the cut after '{before['name']}' by {frames:+d} frames to {target:.2f}s "
                           f"(word '{f['evidence']['word']}')")
        elif check == "loudness":
            ev = f["evidence"]
            tl["metadata"].setdefault("master", {})["loudnorm"] = ev["target_lufs"]
            log.append(f"loudness: normalized to {ev['target_lufs']} LUFS with true peak -1.5 dBTP "
                       f"(was {ev['integrated_lufs']} LUFS, {ev['true_peak_dbtp']} dBTP)")
    track = items(tl)
    track[:] = [it for it in track if all(it is not d for d in drop)]
    return log


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("timeline", type=Path)
    ap.add_argument("--source", type=Path, required=True, help="source media the timeline's clips point into")
    ap.add_argument("--out", type=Path, default=Path("agent_out"))
    ap.add_argument("--captions", type=Path)
    ap.add_argument("--profile", default="youtube", choices=["reels", "youtube"])
    args = ap.parse_args()

    tl = json.loads(args.timeline.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    history = []
    for n in range(1, MAX_ROUNDS + 1):
        rdir = args.out / f"round-{n}"
        rdir.mkdir(exist_ok=True)
        (rdir / "timeline.otio").write_text(json.dumps(tl, indent=1), encoding="utf-8")
        render(tl, args.source, rdir / "edit.mp4")
        report = run(str(rdir / "edit.mp4"), str(args.captions) if args.captions else None, str(rdir / "timeline.otio"), args.profile,
                     media_dir=str(args.source.parent))
        report["video"] = "edit.mp4"  # keep local paths out of published reports
        (rdir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        s = report["summary"]
        print(f"round {n}: score {s['score']}, {s['errors']} errors, {s['warnings']} warnings")
        for f in report["findings"]:
            if f["severity"] != "info":
                print(f"    {f['severity']:5} {f['check']:<13} {f['start_s']:6.2f}s  {f['message']}")
        actions = fix(tl, report) if s["errors"] else []
        history.append({"round": n, "summary": s, "actions": actions,
                        "findings": [{k: f[k] for k in ("check", "severity", "start_s", "message")} for f in report["findings"] if f["severity"] != "info"]})
        for a in actions:
            print(f"  fix: {a}")
        if not s["errors"] or not actions:
            break
    (args.out / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    shutil.copy(args.timeline, args.out / "input.otio")
    print(f"\n{len(history)} rounds, score {history[0]['summary']['score']} -> {history[-1]['summary']['score']}. Output in {args.out}")


if __name__ == "__main__":
    main()
