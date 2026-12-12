import json

from cutcheck import report
from cutcheck.cli import main


def test_score_and_timecode():
    assert report.score(1, 2) == 75 and report.score(10, 0) == 0
    assert report.timecode(62.5, 30) == "01:02:15"
    assert report.timecode(1.999, 30) == "00:02:00" and report.timecode(0.1, 30) == "00:00:03"


def test_black_not_double_reported_as_freeze(videos):
    r = report.run(str(videos["black"]))
    assert [f["check"] for f in r["findings"] if f["severity"] != "info"] == ["black_frames"]
    assert {s["check"] for s in r["skipped"]} == {"caption_sync"}


def test_cli_exit_codes(videos, tmp_path):
    out = tmp_path / "r e.json"
    assert main(["check", str(videos["clean"]), "--out", str(out)]) == 0
    clean = json.loads(out.read_text())
    assert clean["summary"] == {"errors": 0, "warnings": 0, "score": 100}
    assert set(clean["timings_ms"]) >= {"probe", "black_frames", "loudness", "pacing"}
    assert main(["check", str(videos["flash"]), "--out", str(out)]) == 1


def test_review_page(videos, tmp_path):
    out = tmp_path / "rep.json"
    main(["check", str(videos["flash"]), "--out", str(out)])
    assert main(["review", str(videos["flash"]), str(out), "--no-open"]) == 0
    html = (videos["flash"].parent / "review.html").read_text(encoding="utf-8")
    assert "/*__REPORT__*/" not in html and '"flash_frames"' in html and 'const VIDEO_SRC = "flash.mp4"' in html
