from cutcheck.checks import pacing


def test_pacing_long_shot_warns():
    found = pacing.check({"duration": 12.0, "fps": 30}, [1.0], "reels")
    warns = [f for f in found if f["severity"] == "warn"]
    assert len(warns) == 1 and warns[0]["start_s"] == 1.0 and warns[0]["evidence"]["shot_s"] == 11.0
    assert found[1]["evidence"]["hook"] is True


def test_pacing_youtube_and_no_hook():
    found = pacing.check({"duration": 12.0, "fps": 30}, [], "youtube")
    assert [f["severity"] for f in found] == ["info"] and found[0]["evidence"]["median_shot_s"] == 12.0
    hook = pacing.check({"duration": 6.0, "fps": 30}, [4.0], "reels")[1]
    assert hook["evidence"]["hook"] is False and hook["severity"] == "info"
    assert pacing.check({"duration": 6.0, "fps": 30}, [], "reels", text_times=[0.5])[1]["evidence"]["hook"] is True
