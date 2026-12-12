import json
import webbrowser
from importlib.resources import files
from pathlib import Path
from urllib.parse import quote


def _js(value) -> str:
    return json.dumps(value).replace("</", "<\\/")  # keep "</script>" in a caption from closing the tag


def write_review(video: str, report_path: str, open_browser: bool = True) -> Path:
    """Write review.html next to the video, with the report inlined (file:// pages can't fetch report.json)."""
    video_p = Path(video).resolve()
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    missing = {"video", "probe", "profile", "summary", "findings", "skipped"} - set(report if isinstance(report, dict) else ())
    if missing:
        raise ValueError(f"{report_path} is not a cutcheck report (missing {', '.join(sorted(missing))})")
    html = files("cutcheck").joinpath("review_template.html").read_text(encoding="utf-8")
    html = html.replace("/*__REPORT__*/null", _js(report)).replace('/*__VIDEO_SRC__*/""', _js(quote(video_p.name)))
    out = video_p.with_name("review.html")
    out.write_text(html, encoding="utf-8")
    if open_browser:
        webbrowser.open(out.as_uri())
    return out
