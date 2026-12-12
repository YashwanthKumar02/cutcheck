import argparse
import json
import sys
from pathlib import Path

from cutcheck.ffmpeg import FFmpegMissing


def _existing(path: str) -> str:
    if not Path(path).is_file():
        raise argparse.ArgumentTypeError(f"file not found: {path}")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cutcheck", description="Automatic QA checks for edited videos.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="run all checks on a video and write report.json")
    c.add_argument("video", type=_existing)
    c.add_argument("--captions", type=_existing, help="SRT file")
    c.add_argument("--timeline", type=_existing, help="OpenTimelineIO JSON; cuts are read from it instead of detected")
    c.add_argument("--media-dir", help="folder that the timeline's relative media paths point into (default: the timeline's folder)")
    c.add_argument("--profile", choices=["reels", "youtube"], default="reels")
    c.add_argument("--out", default="report.json")
    sub.add_parser("mcp", help="start the stdio MCP server")
    r = sub.add_parser("review", help="write review.html next to the video and open it")
    r.add_argument("video", type=_existing)
    r.add_argument("report", type=_existing)
    r.add_argument("--no-open", action="store_true")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")  # unicode filenames on legacy consoles

    try:
        if args.cmd == "check":
            from cutcheck.report import format_text, run
            Path(args.out).resolve().parent.mkdir(parents=True, exist_ok=True)  # fail before the slow run, not after
            report = run(args.video, args.captions, args.timeline, args.profile, args.media_dir)
            Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(format_text(report))
            print(f"\nreport written to {args.out}")
            return 1 if report["summary"]["errors"] else 0
        if args.cmd == "mcp":
            from cutcheck.mcp_server import serve
            serve()
            return 0
        if args.cmd == "review":
            from cutcheck.review import write_review
            out = write_review(args.video, args.report, open_browser=not args.no_open)
            print(f"wrote {out}")
            return 0
    except (FFmpegMissing, ValueError, RuntimeError, OSError) as e:
        # Unreadable input is exit 2, so a pipeline can tell "broken file" from "edit has errors" (exit 1).
        print(f"cutcheck: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
