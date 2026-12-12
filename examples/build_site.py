"""Build the GitHub Pages demo (docs/) from an agent_loop.py output folder.

    uv run python examples/build_site.py demo_out --site docs
"""
import argparse
import html
import json
import shutil
from pathlib import Path

from cutcheck.review import write_review

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<link rel="icon" href="data:,">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>cutcheck demo: an agent fixes a botched edit</title>
<style>
  :root {{ --bg:#111214; --panel:#1a1b1f; --line:#2a2c31; --text:#e6e6e6; --muted:#9a9ca3; --error:#e5484d; --warn:#f0a531; --ok:#46a758; --focus:#7cb7ff;
          font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif; }}
  body {{ margin:0; background:var(--bg); color:var(--text); }}
  main {{ max-width:860px; margin:0 auto; padding:40px 20px 64px; }}
  h1 {{ font-size:26px; margin:0 0 6px; }}
  h2 {{ font-size:16px; margin:36px 0 10px; }}
  p {{ color:var(--muted); margin:0 0 12px; max-width:68ch; }}
  p strong {{ color:var(--text); font-weight:600; }}
  a {{ color:var(--focus); }}
  a:focus-visible {{ outline:2px solid var(--focus); outline-offset:2px; }}
  .pair {{ display:grid; grid-template-columns:1fr auto 1fr; gap:14px; align-items:stretch; margin-top:22px; }}
  .card {{ background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:16px 18px; text-decoration:none; color:inherit; display:block; }}
  .card:hover {{ border-color:#3a3d44; }}
  .card .label {{ font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }}
  .card .score {{ font-size:34px; font-weight:700; font-variant-numeric:tabular-nums; margin:2px 0; }}
  .card .score small {{ font-size:14px; color:var(--muted); font-weight:400; }}
  .card .open {{ color:var(--focus); font-size:14px; }}
  .arrow {{ align-self:center; color:var(--muted); font-size:22px; }}
  .bad {{ color:var(--error); }} .good {{ color:var(--ok); }}
  ol {{ padding-left:20px; margin:0; }}
  ol > li {{ margin-bottom:16px; }}
  .round-head {{ font-weight:600; }}
  ul.f {{ list-style:none; padding:0; margin:6px 0 0; font-size:14px; }}
  ul.f li {{ padding:3px 0; display:grid; grid-template-columns:52px 1fr; gap:8px; }}
  .sev {{ font-size:11px; font-weight:700; text-transform:uppercase; padding-top:2px; }}
  .sev.error {{ color:var(--error); }} .sev.warn {{ color:var(--warn); }} .sev.fix {{ color:var(--ok); }}
  code {{ font-size:13px; background:var(--panel); padding:1px 5px; border-radius:4px; }}
  footer {{ margin-top:48px; padding-top:16px; border-top:1px solid var(--line); font-size:13px; color:var(--muted); }}
  @media (max-width:640px) {{ .pair {{ grid-template-columns:1fr; }} .arrow {{ transform:rotate(90deg); justify-self:center; }} }}
</style>
</head>
<body>
<main>
  <h1>cutcheck: an agent fixes a botched edit</h1>
  <p>{intro}</p>
  <p>A scripted agent reads cutcheck's report, edits the <a href="demo/input.otio">OpenTimelineIO timeline</a>, re-renders
     and verifies again. No human touched the timeline between rounds. Open either review page to play the edit and jump to each finding.</p>
  <div class="pair">
    <a class="card" href="demo/before/review.html">
      <div class="label">Round 1: the botched edit</div>
      <div class="score bad">{before_score}<small> / 100</small></div>
      <div>{before_counts}</div>
      <div class="open">Open review →</div>
    </a>
    <div class="arrow" aria-hidden="true">→</div>
    <a class="card" href="demo/after/review.html">
      <div class="label">Round {last_round}: after the agent's fixes</div>
      <div class="score good">{after_score}<small> / 100</small></div>
      <div>{after_counts}</div>
      <div class="open">Open review →</div>
    </a>
  </div>
  <h2>What happened each round</h2>
  <ol>{rounds}</ol>
  {extra}
  <h2>Run it yourself</h2>
  <p><code>uv run cutcheck check edit.mp4 --timeline edit.otio</code>, or connect the MCP server and let your agent call
     <code>verify_edit</code>. Source and limits: <a href="{repo}">{repo}</a>.</p>
  <footer>{attribution}</footer>
</main>
</body>
</html>
"""


def counts(s: dict) -> str:
    return f"{s['errors']} errors, {s['warnings']} warnings"


def round_html(r: dict) -> str:
    rows = "".join(f'<li><span class="sev {html.escape(f["severity"])}">{html.escape(f["severity"])}</span>'
                   f'<span>{f["start_s"]:.2f}s · {html.escape(f["check"])}: {html.escape(f["message"])}</span></li>' for f in r["findings"])
    rows += "".join(f'<li><span class="sev fix">fix</span><span>{html.escape(a)}</span></li>' for a in r["actions"])
    s = r["summary"]
    return f'<li><div class="round-head">Round {r["round"]}: score {s["score"]}, {counts(s)}</div><ul class="f">{rows}</ul></li>'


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
    page = PAGE.format(intro=args.intro, before_score=history[0]["summary"]["score"], before_counts=counts(history[0]["summary"]),
                       after_score=history[-1]["summary"]["score"], after_counts=counts(history[-1]["summary"]), last_round=history[-1]["round"],
                       rounds="".join(round_html(r) for r in history), repo=html.escape(args.repo), attribution=args.attribution,
                       extra=args.extra_html.read_text(encoding="utf-8") if args.extra_html else "")
    (args.site / "index.html").write_text(page, encoding="utf-8")
    print(f"site written to {args.site}")


if __name__ == "__main__":
    main()
