"""Regression tests from trying to break cutcheck with hostile inputs."""
import json
import subprocess

import pytest

from cutcheck.checks import caption_sync, flash_frames
from cutcheck.cli import main
from cutcheck.cuts import otio_cuts


def test_short_clip_without_cuts_is_not_a_flash():
    assert flash_frames.check({"duration": 0.067, "fps": 30}, []) == []


def test_srt_windows_1252_empty_backwards_and_past_end(tmp_path):
    latin = tmp_path / "latin.srt"
    latin.write_bytes("1\n00:00:01,000 --> 00:00:02,000\ncaf\xe9\n".encode("cp1252"))
    assert caption_sync.read_srt(str(latin))[0]["lines"] == ["café"]
    empty = tmp_path / "e.srt"
    empty.write_text("not an srt\n")
    assert "no SRT cues" in caption_sync.check(str(empty), [])[0]["message"]
    odd = tmp_path / "odd.srt"
    odd.write_text("1\n00:00:03,000 --> 00:00:01,000\nback\n\n2\n00:01:00,000 --> 00:01:02,000\nlate\n")
    msgs = [f["message"] for f in caption_sync.check(str(odd), [], duration=6.0)]
    assert len(msgs) == 2 and "before it starts" in msgs[0] and "after the video ends" in msgs[1]


@pytest.mark.parametrize("doc", ["{nope", json.dumps({"tracks": {"children": []}}),
                                 json.dumps({"tracks": {"children": [{"children": [{"source_range": None}]}]}})])
def test_bad_otio_gives_clear_error(tmp_path, doc):
    p = tmp_path / "t.otio"
    p.write_text(doc)
    with pytest.raises(ValueError):
        otio_cuts(str(p))


@pytest.mark.parametrize("content", [b"", b"hello", None])
def test_unreadable_video_exits_2(tmp_path, videos, content, capsys):
    p = tmp_path / "bad file.mp4"
    p.write_bytes(videos["clean"].read_bytes()[:20000] if content is None else content)  # None = truncated mp4
    assert main(["check", str(p), "--out", str(tmp_path / "r.json")]) == 2
    assert "cutcheck:" in capsys.readouterr().err


def test_audio_only_and_cover_art_exit_2(tmp_path, videos):
    mp3 = tmp_path / "cover.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(videos["clean"]), "-f", "lavfi", "-i", "color=c=red:s=64x64:d=1",
                    "-map", "0:a", "-map", "1:v", "-c:v", "mjpeg", "-disposition:v", "attached_pic", "-t", "2", str(mp3)], check=True)
    assert main(["check", str(mp3), "--out", str(tmp_path / "r.json")]) == 2


def test_out_dir_is_created(tmp_path, videos):
    out = tmp_path / "new dir" / "deeper" / "r.json"
    assert main(["check", str(videos["clean"]), "--out", str(out)]) == 0 and out.exists()


@pytest.mark.parametrize("doc", ["{]", '{"findings": []}', "[]"])
def test_review_rejects_non_reports(tmp_path, videos, doc):
    r = tmp_path / "r.json"
    r.write_text(doc)
    assert main(["review", str(videos["clean"]), str(r), "--no-open"]) == 2


def test_review_escapes_script_in_report(tmp_path, videos):
    from cutcheck.review import write_review
    rep = {"video": "v", "probe": {"duration": 6, "fps": 30}, "profile": "reels", "summary": {"errors": 0, "warnings": 0, "score": 100},
           "findings": [{"check": "c", "severity": "info", "start_s": 0, "end_s": 1, "message": "</script><script>alert(1)</script>", "evidence": {}}],
           "skipped": []}
    r = tmp_path / "r.json"
    r.write_text(json.dumps(rep))
    html = write_review(str(videos["clean"]), str(r), open_browser=False).read_text(encoding="utf-8")
    assert html.count("</script>") == 1  # only the page's own closing tag


def test_broken_timeline_falls_back_to_scene_detection(tmp_path, videos):
    from cutcheck.report import run
    t = tmp_path / "bad.otio"
    t.write_text("{nope")
    r = run(str(videos["flash"]), timeline=str(t))
    assert r["cuts"]["source"] == "scene_detect" and r["summary"]["errors"] == 1
    assert r["skipped"][0]["check"] == "cuts"


def test_flicker_is_one_warning_not_many_errors():
    cuts = [1.0 + i / 30 for i in range(20)]  # a cut every frame for 20 frames
    found = flash_frames.check({"duration": 4.0, "fps": 30}, cuts)
    assert [f["severity"] for f in found] == ["warn"] and found[0]["evidence"]["shots"] == 19


def test_isolated_flash_still_error_and_edges_ignored():
    found = flash_frames.check({"duration": 4.0, "fps": 30}, [0.033, 2.0, 2.0667])
    assert [(f["severity"], f["start_s"]) for f in found] == [("error", 2.0)]
