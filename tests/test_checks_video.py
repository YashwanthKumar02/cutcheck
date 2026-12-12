import pytest

from conftest import FRAME
from cutcheck.checks import flash_frames, frozen_frames
from cutcheck.cuts import detect_cuts
from cutcheck.probe import probe


def bad(findings):
    return [f for f in findings if f["severity"] in ("error", "warn")]


def run_flash(path):
    return flash_frames.check(probe(str(path)), detect_cuts(str(path)))


def test_flash_frames(videos):
    found = run_flash(videos["flash"])
    assert len(found) == 1 and found[0]["evidence"]["frames"] == 2
    assert found[0]["start_s"] == pytest.approx(3.0, abs=FRAME)


def test_flash_clean(videos):
    assert run_flash(videos["clean"]) == []
    assert detect_cuts(str(videos["clean"])) == []


def test_frozen_frames(videos):
    found = bad(frozen_frames.check(str(videos["frozen"]), probe(str(videos["frozen"]))))
    assert len(found) == 1
    assert found[0]["start_s"] == pytest.approx(2.0, abs=FRAME) and found[0]["end_s"] == pytest.approx(4.5, abs=FRAME)


def test_frozen_over_speech_is_info(videos):
    words = [{"word": "hello", "start": 2.5, "end": 3.0}]
    found = frozen_frames.check(str(videos["frozen"]), probe(str(videos["frozen"])), words=words)
    assert [f["severity"] for f in found] == ["info"]


def test_frozen_clean(videos):
    assert frozen_frames.check(str(videos["clean"]), probe(str(videos["clean"]))) == []
