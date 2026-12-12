# Evaluation on real exports

Two parts: one real-footage run done while building cutcheck (below), and a template to fill in from real Cardboard exports.

## Done: Tears of Steel (finished film, unedited)

The full 12:14 film, 720p release, English SRT, `--profile youtube`. Runtime 1 min 50 s on a laptop CPU. Two runs give identical reports.
Each finding was checked by eye (frame grabs) or against the audio. A finished film has no glitches, so this measures false alarms.

| Check | Findings | Verdict |
|---|---|---|
| black_frames | 1 error, 2 warn, 6 info | All intended. Error: a 0.25 s hard cut to black in the credits. Warn: the 5.5 s lead-in to the title card and the 4 s license end card, both with the score playing under them. Info: opening and closing black, and four dips reached by a fade. |
| flash_frames | 1 error | Intended: a 2-frame drawing in the credits montage. Looks the same as a stray clip in the render. |
| loudness | 1 error | **True**: the release's MP3 track peaks at +1.2 dBTP. |
| mid_word_cut | 5 warn | Picture cuts during dialogue, probably intended L-cuts. Without a timeline this check only warns. Not verified by ear. |
| caption_sync | 12 warn, 25 info (cues with no detected speech) | **2 true** (43-character lines), **1 true** text mismatch (cue 9 includes the on-screen text "Fourty years later"), 9 mismatches unverified. Whisper heard almost no speech in minutes 7–12 (loud action music). |
| dead_air | 3 warn | Intended: opening, pre-credits pause, end. |

Before fixing the false-alarm patterns found here (leading black, black reached by a fade or held under the soundtrack, cues with no detected speech, multi-second "words" from Whisper), the same run gave 14 errors and 42 warnings; the first round of fixes brought it to 8 and 19, the black fixes to 3 and 22. Whisper's random retries also made two runs disagree (10 vs 12 caption warnings); decoding is now deterministic.

## Done: botched Tears of Steel cut + agent loop

[examples/tears_of_steel_botched.otio](../examples/tears_of_steel_botched.otio) plants 4 defects. cutcheck found all 4 as errors with no false alarms. The agent loop fixed them in one round (score 35 → 100). The mid-word fix was checked against the source loudness envelope: "awesome" ends at about 29.64 s, the new cut is at 29.667 s, and the next word starts at 29.78 s.
Lesson: Whisper can't verify such fixes. On the untouched source, it transcribed audio ending mid-word as a clean "awesome." and audio ending after the word as "awesome and".

# Template: real Cardboard exports

Fill this in by running cutcheck on real edited videos and checking every finding by eye in the review page.
Nothing in this part has been measured yet.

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
