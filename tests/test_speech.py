import pytest

from conftest import FRAME
from cutcheck.checks import mid_word_cut
from cutcheck.cuts import detect_cuts
from cutcheck.whisper_words import transcribe


def test_mid_word_logic():
    words = [{"word": "hello", "start": 1.0, "end": 1.5}, {"word": "world", "start": 1.6, "end": 2.0}]
    assert mid_word_cut.check(words, [1.55, 1.06, 2.5]) == []  # gap, within margin, after speech
    [f] = mid_word_cut.check(words, [1.3])
    assert f["evidence"]["word"] == "hello" and f["evidence"]["suggested_cut_s"] == 1.5
    assert f["severity"] == "warn"  # from the render alone it could be an intended L-cut
    assert mid_word_cut.check([{"word": "x", "start": 1.0, "end": 3.0}], [2.0]) == []  # implausible 2 s word


def test_mid_word_cut(midword):
    path, cut, word = midword
    cuts = detect_cuts(str(path))
    assert cuts and cuts[0] == pytest.approx(cut, abs=FRAME)
    words = transcribe(str(path))
    found = mid_word_cut.check(words, cuts)
    assert len(found) == 1, (words, cuts)
    assert found[0]["start_s"] == pytest.approx(cut, abs=FRAME)
    assert word.lower() in found[0]["evidence"]["word"].lower()


def test_no_words_on_tone(videos):
    assert transcribe(str(videos["clean"])) == []


def test_snap_to_pauses():
    from cutcheck.whisper_words import snap_to_pauses
    words = [{"word": "a", "start": 0.75, "end": 1.69}, {"word": "b", "start": 2.5, "end": 2.9}]
    pauses = [(0.0, 1.12), (2.2, 2.45)]
    a, b = snap_to_pauses(words, pauses)
    assert (a["start"], a["end"]) == (1.12, 2.2)
    assert (b["start"], b["end"]) == (2.5, 2.9)  # no pause after b: unchanged


GOOD_CUE = "1\n00:00:01,000 --> 00:00:02,300\nCongratulations!\n"
BAD_CUES = GOOD_CUE + ("\n2\n00:00:02,200 --> 00:00:02,500\nCongratulations\n"
                       "\n3\n00:00:03,000 --> 00:00:04,500\nThis caption line is much longer than forty-two chars\n")


def test_srt_parse():
    from cutcheck.checks.caption_sync import parse_srt
    assert parse_srt("﻿" + BAD_CUES.replace("\n", "\r\n"))[1] == {"start": 2.2, "end": 2.5, "lines": ["Congratulations"]}


@pytest.fixture(scope="session")
def midword_words(midword):
    return transcribe(str(midword[0]))


def test_caption_sync_clean(tmp_path, midword_words):
    from cutcheck.checks import caption_sync
    srt = tmp_path / "good subs.srt"
    srt.write_text(GOOD_CUE, encoding="utf-8")
    assert caption_sync.check(str(srt), midword_words) == []


def test_caption_sync_defects(tmp_path, midword_words):
    from cutcheck.checks import caption_sync
    srt = tmp_path / "bad subs.srt"
    srt.write_text(BAD_CUES, encoding="utf-8")
    found = caption_sync.check(str(srt), midword_words)
    kinds = [(f["evidence"]["cue"], f["message"].split(" ", 3)[2]) for f in found]
    assert [f["evidence"]["cue"] for f in found] == [2, 2, 3, 3], kinds
    overlap, short, long_line, no_speech = found
    assert "overlap" in overlap["message"] and overlap["start_s"] == pytest.approx(2.2, abs=FRAME)
    assert "too short" in short["message"] and "char line" in long_line["message"]
    assert no_speech["severity"] == "info" and "no speech detected" in no_speech["message"]


def test_caption_text_mismatch_over_speech(tmp_path):
    from cutcheck.checks import caption_sync
    srt = tmp_path / "wrong.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:03,000\nthe weather is lovely today\n", encoding="utf-8")
    heard = [{"word": w, "start": 1.0 + i * 0.4, "end": 1.3 + i * 0.4} for i, w in enumerate("we have to follow our passions".split())]
    [f] = caption_sync.check(str(srt), heard)
    assert f["severity"] == "warn" and "matches only 0%" in f["message"]
