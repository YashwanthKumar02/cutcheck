"""Build the GitHub Pages demo (docs/) from an agent_loop.py output folder.

    uv run python examples/build_site.py demo_out --site docs
"""
import argparse
import html
import json
import shutil
from pathlib import Path

from cutcheck.report import plural, timecode
from cutcheck.review import write_review

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<link rel="icon" href="data:,">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>cutcheck demo: an agent fixes a botched edit</title>
<style>
  :root {{ --bg:#1b1b1d; --panel:#232326; --track:#2a2a2e; --line:#36363b; --text:#ececee; --muted:#a3a3ab; --dim:#93939b;
          --error:#ff5d5d; --warn:#f5b041; --info:#7aa2ff; --ok:#4cc38a; --clip:#35586b; --clip2:#3f6779; --focus:#9cc2ff;
          --mono:ui-monospace,"Cascadia Mono","SF Mono",Consolas,monospace;
          font:15px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif; color-scheme:dark; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text); }}
  main {{ max-width:1180px; margin:0 auto; padding:44px 24px 72px; }}
  a {{ color:var(--focus); }}
  :focus-visible {{ outline:2px solid var(--focus); outline-offset:2px; }}
  .lede {{ max-width:760px; }}
  h1 {{ font-size:clamp(28px,4vw,40px); line-height:1.15; letter-spacing:-.01em; margin:0 0 14px; font-weight:650; }}
  h2 {{ font-size:20px; margin:56px 0 6px; font-weight:600; }}
  p {{ color:var(--muted); margin:0 0 12px; max-width:72ch; }}
  p strong {{ color:var(--text); font-weight:600; }}
  code {{ font-family:var(--mono); font-size:13px; background:var(--panel); border:1px solid var(--line); padding:1px 5px; border-radius:4px; color:var(--text); }}

  .monitors {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; margin-top:30px; }}
  .monitor {{ background:var(--panel); border:1px solid var(--line); border-radius:8px; overflow:hidden; }}
  .mon-head {{ display:flex; justify-content:space-between; align-items:baseline; padding:10px 14px; border-bottom:1px solid var(--line); }}
  .mon-head b {{ font-weight:600; }} .mon-head span {{ color:var(--dim); font-family:var(--mono); font-size:12px; }}
  .monitor video {{ display:block; width:100%; background:#000; }}
  .strip {{ position:relative; height:30px; background:var(--track); border-top:1px solid var(--line); border-bottom:1px solid var(--line); }}
  .strip .clip {{ position:absolute; top:4px; bottom:4px; background:var(--clip); border:1px solid rgba(255,255,255,.12); border-radius:2px; }}
  .strip .clip.alt {{ background:var(--clip2); }}
  .strip .mark {{ position:absolute; top:0; bottom:0; min-width:3px; border-top:3px solid; }}
  .mark.error {{ border-color:var(--error); background:rgba(255,93,93,.35); }} .mark.warn {{ border-color:var(--warn); background:rgba(245,176,65,.3); }}
  .mon-foot {{ display:flex; align-items:center; gap:14px; flex-wrap:wrap; padding:12px 14px; }}
  .badge {{ font-weight:600; font-size:13px; padding:4px 9px; border-radius:4px; border:1px solid currentColor; }}
  .badge.fail {{ color:var(--error); background:rgba(255,93,93,.1); }} .badge.warn {{ color:var(--warn); background:rgba(245,176,65,.1); }}
  .badge.pass {{ color:var(--ok); background:rgba(76,195,138,.1); }}
  .score {{ font-size:24px; font-weight:700; font-variant-numeric:tabular-nums; line-height:1; }}
  .score small {{ font-size:13px; color:var(--muted); font-weight:400; }}
  .counts {{ color:var(--muted); font-size:14px; }}
  .open {{ margin-left:auto; font-size:14px; text-decoration:none; border:1px solid var(--line); border-radius:4px; padding:5px 10px; color:var(--text); background:var(--track); }}
  .open:hover {{ border-color:var(--dim); }}

  .round {{ margin-top:18px; border:1px solid var(--line); border-radius:8px; overflow:hidden; }}
  .round-head {{ display:flex; gap:14px; align-items:baseline; padding:10px 14px; background:var(--panel); border-bottom:1px solid var(--line); font-weight:600; }}
  .round-head span {{ color:var(--muted); font-weight:400; font-size:14px; }}
  .ev {{ display:grid; grid-template-columns:70px 92px 1fr; gap:14px; padding:8px 14px; border-bottom:1px solid var(--line); border-left:3px solid transparent; font-size:14px; }}
  .ev:last-child {{ border-bottom:0; }}
  .ev.error {{ border-left-color:var(--error); }} .ev.warn {{ border-left-color:var(--warn); }} .ev.info {{ border-left-color:var(--info); }} .ev.fix {{ border-left-color:var(--ok); background:rgba(76,195,138,.05); }}
  .ev .tc {{ font-family:var(--mono); font-size:12px; color:var(--dim); padding-top:2px; }}
  .sev {{ font-size:12px; font-weight:600; }}
  .sev.error {{ color:var(--error); }} .sev.warn {{ color:var(--warn); }} .sev.info {{ color:var(--info); }} .sev.fix {{ color:var(--ok); }}
  .ev .check {{ color:var(--muted); }}

  ul.f {{ list-style:none; padding:0; margin:14px 0; border:1px solid var(--line); border-radius:8px; overflow:hidden; }}
  ul.f li {{ display:grid; grid-template-columns:84px 1fr; gap:14px; padding:10px 14px; border-bottom:1px solid var(--line); font-size:14px; color:var(--muted); }}
  ul.f li:last-child {{ border-bottom:0; }}
  ul.f strong {{ color:var(--text); font-weight:600; }}
  .run {{ background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:16px 18px; margin-top:14px; }}
  .run p:last-child {{ margin-bottom:0; }}
  footer {{ margin-top:56px; padding-top:16px; border-top:1px solid var(--line); font-size:13px; color:var(--dim); }}
  footer a {{ color:var(--muted); }}
  @media (max-width:760px) {{ .monitors {{ grid-template-columns:1fr; }} .ev {{ grid-template-columns:58px 1fr; }} .ev .tc {{ display:none; }} ul.f li {{ grid-template-columns:1fr; gap:4px; }} }}
</style>
</head>
<body>
<main>
  <div class="lede">
    <h1>cutcheck: an agent fixes a botched edit</h1>
    <p>{intro}</p>
    <p>A scripted agent reads cutcheck's report, edits the <a href="demo/input.otio">OpenTimelineIO timeline</a>, re-renders
       and checks again. No person touched the timeline between rounds. Play either cut below, or open its review to scrub the
       timeline and jump to each finding.</p>
  </div>
  <div class="monitors">
    {before_monitor}
    {after_monitor}
  </div>
  <h2>What the agent changed</h2>
  <p>Each round: what cutcheck found, then the timeline edits the agent made in response.</p>
  {rounds}
  {extra}
  <h2>Run it yourself</h2>
  <div class="run">
    <p><code>uv run cutcheck check edit.mp4 --timeline edit.otio</code>, or connect the MCP server and let your agent call
       <code>verify_edit</code>.</p>
    <p>Source, tests and known limits: <a href="{repo}">{repo}</a></p>
  </div>
  <footer>{attribution}</footer>
</main>
</body>
</html>
"""


def counts(s: dict) -> str:
    return f"{plural(s['errors'], 'error')}, {plural(s['warnings'], 'warning')}"


def badge(s: dict) -> str:
    cls, text = ("fail", "Failed QC") if s["errors"] else ("warn", "Passed with warnings") if s["warnings"] else ("pass", "Passed QC")
    return f'<span class="badge {cls}">{text}</span>'


def strip(report: dict) -> str:
    """The cut's shots as clips, with its timed findings marked on top, like a track in an editor."""
    dur = report["probe"]["duration"] or 1
    pct = lambda t: f"{100 * min(max(t, 0), dur) / dur:.3f}%"
    bounds = [0, *sorted(c for c in report["cuts"]["times_s"] if 0 < c < dur), dur]
    out = "".join(f'<div class="clip{" alt" if i % 2 else ""}" style="left:{pct(a)};width:calc({pct(b - a)} - 1px)"></div>'
                  for i, (a, b) in enumerate(zip(bounds, bounds[1:])))
    out += "".join(f'<div class="mark {f["severity"]}" style="left:{pct(f["start_s"])};width:{pct(f["end_s"] - f["start_s"])}"></div>'
                   for f in report["findings"] if f["severity"] in ("error", "warn") and f["end_s"] - f["start_s"] < 0.9 * dur)
    return f'<div class="strip" aria-hidden="true">{out}</div>'


def monitor(name: str, title: str, rnd: int, report: dict) -> str:
    s = report["summary"]
    return (f'<section class="monitor" aria-label="{title}"><div class="mon-head"><b>{title}</b><span>Round {rnd} &nbsp; '
            f'{timecode(report["probe"]["duration"], report["probe"]["fps"])}</span></div>'
            f'<video src="demo/{name}/edit.mp4" controls preload="metadata" playsinline></video>{strip(report)}'
            f'<div class="mon-foot">{badge(s)}<div class="score">{s["score"]}<small> / 100</small></div>'
            f'<div class="counts">{counts(s)}</div><a class="open" href="demo/{name}/review.html">Open the review</a></div></section>')


def round_html(r: dict, fps: float) -> str:
    rows = "".join(f'<div class="ev {html.escape(f["severity"])}"><span class="sev {html.escape(f["severity"])}">{html.escape(f["severity"])}</span>'
                   f'<span class="tc">{timecode(f["start_s"], fps)}</span><span><span class="check">{html.escape(f["check"])}</span> '
                   f'{html.escape(f["message"])}</span></div>' for f in r["findings"])
    rows += "".join(f'<div class="ev fix"><span class="sev fix">fix</span><span class="tc"></span><span>{html.escape(a)}</span></div>' for a in r["actions"])
    s = r["summary"]
    return f'<div class="round"><div class="round-head">Round {r["round"]}<span>score {s["score"]}, {counts(s)}</span></div>{rows}</div>'


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("loop_out", type=Path)
    ap.add_argument("--site", type=Path, default=Path("docs"))
    ap.add_argument("--intro", default="")
    ap.add_argument("--extra-html", type=Path, help="HTML fragment inserted before 'Run it yourself'")
    ap.add_argument("--attribution", default="")
    ap.add_argument("--repo", default="https://github.com/YashwanthKumar02/cutcheck")
    args = ap.parse_args()

    history = json.loads((args.loop_out / "history.json").read_text(encoding="utf-8"))
    demo = args.site / "demo"
    for name, n in (("before", history[0]["round"]), ("after", history[-1]["round"])):
        d = demo / name
        d.mkdir(parents=True, exist_ok=True)
        for f in ("edit.mp4", "report.json", "timeline.otio"):
            shutil.copy(args.loop_out / f"round-{n}" / f, d / f)
        write_review(str(d / "edit.mp4"), str(d / "report.json"), open_browser=False)
    shutil.copy(args.loop_out / "input.otio", demo / "input.otio")
    (args.site / ".nojekyll").write_text("")  # serve files as-is
    reports = [json.loads((demo / name / "report.json").read_text(encoding="utf-8")) for name in ("before", "after")]
    fps = reports[0]["probe"]["fps"] or 30
    page = PAGE.format(intro=args.intro, before_monitor=monitor("before", "The botched edit", history[0]["round"], reports[0]),
                       after_monitor=monitor("after", "After the agent's fixes", history[-1]["round"], reports[1]),
                       rounds="".join(round_html(r, fps) for r in history), repo=html.escape(args.repo), attribution=args.attribution,
                       extra=args.extra_html.read_text(encoding="utf-8") if args.extra_html else "")
    (args.site / "index.html").write_text(page, encoding="utf-8")
    print(f"site written to {args.site}")


if __name__ == "__main__":
    main()
