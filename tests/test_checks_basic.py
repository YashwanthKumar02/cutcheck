import pytest

from conftest import FRAME
from cutcheck.checks import black_frames, dead_air, loudness
from cutcheck.probe import probe


def bad(findings):
    return [f for f in findings if f["severity"] in ("error", "warn")]


def test_probe(videos):
    p = probe(str(videos["clean"]))
    assert p["fps"] == 30 and p["width"] == 640 and p["has_audio"] and abs(p["duration"] - 6) < 0.1


def test_black_frames(videos):
    found = bad(black_frames.check(str(videos["black"]), probe(str(videos["black"]))))
    assert len(found) == 1 and found[0]["severity"] == "error"
    assert found[0]["start_s"] == pytest.approx(2.0, abs=FRAME) and found[0]["end_s"] == pytest.approx(2.5, abs=FRAME)


def test_dead_air(videos):
    found = bad(dead_air.check(str(videos["silence"]), probe(str(videos["silence"]))))
    assert len(found) == 1
    assert found[0]["start_s"] == pytest.approx(2.0, abs=FRAME) and found[0]["end_s"] == pytest.approx(4.0, abs=FRAME)


def test_loudness(videos):
    found = bad(loudness.check(str(videos["loud"]), probe(str(videos["loud"]))))
    assert [f["severity"] for f in found] == ["warn"]
    assert found[0]["evidence"]["integrated_lufs"] == pytest.approx(-8, abs=1)


@pytest.mark.parametrize("check", [black_frames, dead_air, loudness])
def test_clean_has_no_findings(videos, check):
    assert bad(check.check(str(videos["clean"]), probe(str(videos["clean"])))) == []
