"""Timeline-aware mid-word check: words are looked up in the source media around each clip edge."""
import json
import subprocess

import pytest

from cutcheck.checks import mid_word_cut
from cutcheck.cuts import otio_clip_edges

EDGE = {"index": 2, "name": "A", "media": "m.mov", "record_in": 0.0, "record_out": 2.0, "source_in": 10.0, "source_out": 12.0}


def fake_words(media, start, dur):
    return [{"word": "awesome", "start": 11.60, "end": 12.25}, {"word": "hello", "start": 9.85, "end": 10.40}]


def test_source_check_out_and_in_edges():
    out_edge, in_edge = mid_word_cut.check_source([EDGE], fake_words)
    assert (out_edge["evidence"]["edge"], out_edge["evidence"]["shift_s"], out_edge["severity"]) == ("out", 0.25, "error")
    assert out_edge["start_s"] == 2.0 and out_edge["evidence"]["suggested_cut_s"] == 2.25 and out_edge["evidence"]["clip_index"] == 2
    assert (in_edge["evidence"]["edge"], in_edge["evidence"]["shift_s"]) == ("in", -0.15)


def test_refined_boundary_on_the_cut_is_not_flagged():
    assert mid_word_cut.check_source([EDGE], fake_words, refine=lambda media, t: 12.0 if t > 11 else 10.0) == []


def test_otio_clip_edges_resolves_media(tmp_path):
    media = tmp_path / "src clip.mov"
    media.write_bytes(b"x")

    def clip(start, dur):
        return {"OTIO_SCHEMA": "Clip.2", "name": "c", "media_reference": {"target_url": "src%20clip.mov"},
                "source_range": {"start_time": {"value": start, "rate": 24}, "duration": {"value": dur, "rate": 24}}}
    tl = {"tracks": {"children": [{"kind": "Video", "children": [
        clip(240, 48), {"OTIO_SCHEMA": "Gap.1", "source_range": {"duration": {"value": 12, "rate": 24}}}, clip(480, 24)]}]}}
    p = tmp_path / "t.otio"
    p.write_text(json.dumps(tl))
    a, b = otio_clip_edges(str(p))
    assert (a["source_in"], a["source_out"], a["record_out"]) == (10.0, 12.0, 2.0)
    assert (b["index"], b["record_in"], b["source_in"]) == (2, 2.5, 20.0)
    media.unlink()
    with pytest.raises(FileNotFoundError):
        otio_clip_edges(str(p))


def test_quietest_point_finds_the_gap(tmp_path):
    from cutcheck.whisper_words import quietest_point
    wav = tmp_path / "gap.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=300:duration=2",
                    "-af", "volume=enable='between(t,1.0,1.08)':volume=0", str(wav)], check=True)
    assert 1.0 <= quietest_point(str(wav), 0.92) <= 1.08
