"""Regexes tested against captured ffmpeg 9.1 stderr."""
from pathlib import Path

from cutcheck.checks import black_frames, dead_air, loudness

SAMPLES = Path(__file__).parent / "samples"
DETECT = (SAMPLES / "detect_stderr.txt").read_text()


def test_black_parse():
    assert black_frames.parse(DETECT) == [(2.0, 2.5)]


def test_silence_parse_with_open_end():
    assert dead_air.parse(DETECT, duration=6.0) == [(1.002667, 2.517333), (5.2, 6.0)]


def test_ebur128_parse():
    assert loudness.parse((SAMPLES / "ebur128_stderr.txt").read_text()) == (-22.1, -17.8)


def test_showinfo_parse():
    from cutcheck.cuts import parse_showinfo
    assert parse_showinfo(DETECT) == [2.0, 2.5, 4.0, 4.066667]


def test_freeze_parse():
    from cutcheck.checks import frozen_frames
    assert frozen_frames.parse(DETECT, 6.0) == [(2.0, 2.5), (4.5, 5.5)]


def test_otio_cuts(tmp_path):
    import json
    from cutcheck.cuts import otio_cuts

    def clip(frames):
        return {"OTIO_SCHEMA": "Clip.2", "source_range": {"duration": {"value": frames, "rate": 30}, "start_time": {"value": 0, "rate": 30}}}
    tl = {"OTIO_SCHEMA": "Timeline.1", "tracks": {"children": [
        {"OTIO_SCHEMA": "Track.1", "kind": "Video", "children": [clip(60), {"OTIO_SCHEMA": "Transition.1"}, clip(2), clip(90)]}]}}
    p = tmp_path / "t l.otio"
    p.write_text(json.dumps(tl))
    assert otio_cuts(str(p)) == [2.0, 2.0667]
