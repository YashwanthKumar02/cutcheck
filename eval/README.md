# Evaluation on real exports

Fill this in by running cutcheck on real edited videos and checking every finding by eye in the review page.
Nothing below has been measured yet.

## Setup

- Videos: _N_ exports, _total minutes_ min, sources: _(e.g. Cardboard Director cuts, talking-head reels, YouTube long-form)_
- Command: `uv run cutcheck check <video> --profile <reels|youtube> [--captions ...]`
- cutcheck version / commit: _
- Whisper model: base (set `CUTCHECK_WHISPER_MODEL` to change)
- Machine and runtime per minute of video: _

## Findings per check

"True positive" = a real problem a human editor would fix. "False positive" = not a problem. "Missed" = a problem you saw that cutcheck didn't report.

| Check | Findings | Confirmed true | False positive | Missed (seen by eye) | Notes |
|---|---|---|---|---|---|
| black_frames | | | | | |
| frozen_frames | | | | | |
| flash_frames | | | | | |
| dead_air | | | | | |
| loudness | | | | | |
| mid_word_cut | | | | | |
| caption_sync | | | | | |
| pacing (warn only) | | | | | |

## Per-video log

| Video | Duration | Profile | Errors | Warnings | Score | Notes |
|---|---|---|---|---|---|---|
| | | | | | | |

## Observations

- _Which false positives repeat, and which threshold would fix them_
- _What the checks miss that matters most_
