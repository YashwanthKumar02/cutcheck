# cutcheck

cutcheck checks an exported video edit for glitches (black, frozen and flash frames), dead air, loudness, cuts that land mid-word, caption sync and pacing, and returns a timestamped report that an editing agent or a person can act on.

**[Live demo](https://yashwanthkumar02.github.io/cutcheck/)**: a botched 17-second cut of *Tears of Steel* (a clip ending inside a word, stray frames, a black gap, clipped audio). A scripted agent reads cutcheck's report, fixes the OpenTimelineIO timeline, and re-verifies: **35 → 100 in two rounds**. Open the review pages to play each version and jump to every finding.

![Review page for the botched Tears of Steel cut](docs/review.png)
<sub>*Tears of Steel* (CC) Blender Foundation, [mango.blender.org](https://mango.blender.org), CC BY 3.0.</sub>

## Run it in 3 commands

Needs [uv](https://docs.astral.sh/uv/) and ffmpeg on PATH (`winget install Gyan.FFmpeg`, `brew install ffmpeg`, `apt install ffmpeg`).

```sh
git clone https://github.com/YashwanthKumar02/cutcheck.git && cd cutcheck
uv sync
uv run cutcheck check "my video.mp4" --captions subs.srt
```

The first run downloads the Whisper `base` model (~150 MB). Then:

```sh
uv run cutcheck review "my video.mp4" report.json   # writes review.html next to the video and opens it
```

The review page lays the report out like an editing timeline: the shots as clips on a picture track, the audio waveform, and each finding marked where it happens. Drag to scrub, press <kbd>N</kbd>/<kbd>P</kbd> to step through findings and the arrow keys to move one frame.

On Windows machines with Smart App Control, the generated `cutcheck.exe` launcher can be blocked. Use `uv run python -m cutcheck ...` instead; it behaves the same.

```
cutcheck check <video> [--captions file.srt] [--timeline file.otio] [--profile reels|youtube] [--out report.json]
```

- Exit code 1 if there is any error-severity finding, 0 otherwise, 2 if the input can't be read (missing, corrupt or truncated file, no video stream, bad report) or ffmpeg is missing. A pipeline can tell "broken file" from "edit has errors".
- `report.json`: `{video, probe, profile, cuts, summary: {errors, warnings, score}, findings: [...], skipped: [...], timings_ms}`.
- Each finding: `{check, severity: error|warn|info, start_s, end_s, message, evidence}`.
- Timecodes (terminal and review page) are `mm:ss:ff`, where `ff` is the frame number within the second.
- **Score** = `max(0, 100 - 15 × errors - 5 × warnings)`. Info findings don't count.

## Checks and their limits

| Check | How | Severity | Limits |
|---|---|---|---|
| `black_frames` | ffmpeg `blackdetect` (≥0.1 s, pix_th 0.10, pic_th 0.98), then the brightness of the frames on either side and the audio level inside | error; info if it opens or ends the video or is reached by a fade (3+ frames in a row changing brightness); warn if ≥1 s with sound still playing under it (a timeline gap renders silent) | A short hard cut to black with sound under it is still an error: on the finished *Tears of Steel*, 1 of 6 mid-film blacks (0.25 s, in the credits). A gap in the video track over a music bed that runs ≥1 s only warns. Very dark shots can trip it; raise `pixel_threshold`. |
| `frozen_frames` | ffmpeg `freezedetect` (-60 dB, ≥1 s) | warn; info if >2 s with speech underneath (likely a hold) | Static shots (slides, locked-off talking head with little motion) look frozen. Freezes mostly inside a black gap are dropped, since `black_frames` already reports them. |
| `flash_frames` | Cuts from `select='gt(scene,0.3)',showinfo`; shots under 3 frames with a cut on both sides | error; a run of 3+ short shots in a row is one warn ("flicker, strobe or fast motion") | Scene detection only sees hard cuts: dissolves and fades are missed (tested). Flicker and strobes register as many cuts (tested: a 6 Hz brightness strobe gave 73 false cuts, now collapsed into one warning). Fast pans and heavy noise gave no false cuts in testing. Cuts in the first 0.1 s are ignored. Pass `--timeline` to use the edit's real cut list. |
| `dead_air` | ffmpeg `silencedetect` (-35 dB, ≥0.7 s), ignoring the first and last 0.3 s | warn | Quiet room tone above -35 dB is not "silent". A music bed hides dead air in the voice track. |
| `loudness` | ffmpeg `ebur128=peak=true`: integrated LUFS and true peak | warn outside -14 LUFS ±2 (both profiles); error if true peak > -1 dBTP | Whole-file measurement only; no per-section loudness jumps. |
| `mid_word_cut` | **With a timeline** (`--timeline`): for each clip's in and out point, Whisper transcribes ~3.5 s of the *source* media, where the word is still whole, and the suggested boundary is snapped to the nearest energy dip (±150 ms). **Without one**: Whisper on the rendered audio, word times shifted +150 ms and snapped to pauses. A cut more than 80 ms inside a word is flagged | Timeline: error if ≥150 ms inside, warn otherwise, with `clip_index`, `edge` and `shift_s` to apply. Rendered only: always warn, because an L-cut (picture cuts while dialogue continues) looks identical to a botched hard cut | Rendered audio can't show what a hard cut removed, and Whisper autocompletes truncated words ("awe-" was transcribed as "awesome"), so the timeline method is the reliable one. On the demo it caught the planted cut, 305 ms inside "awesome", and the fix put the cut in the 100 ms gap before the next word (checked against the loudness envelope). Whisper places boundaries early (mean -150 ms, sd ~85 ms on synthetic speech). [eval/mid_word_bench.py](eval/mid_word_bench.py) (render mode, 66 synthetic words): 62/66 mid-word cuts and 13/62 clean cuts flagged. Speech under loud music is often missed. |
| `caption_sync` | SRT only (UTF-8, falls back to Windows-1252): backwards cues, cues after the video ends, overlapping cues, cues under 0.7 s, lines over 42 chars, cue text matching under 50% of the words heard (fuzzy, ±0.3 s window) | warn; info when no speech was heard under a cue | The text check depends on Whisper, which misses speech under loud music (on *Tears of Steel* it heard almost nothing in minutes 7–12), so a cue with no detected speech is info, not a warning. A file with no parseable cues (empty, WebVTT) is one warning. Burned-in captions aren't read (no OCR). |
| `pacing` | Shot lengths from the cut list; reels: is there a cut or caption cue in the first 3 s | info; warn for a reels shot over 8 s | "Hook" only knows cuts and SRT cues, not on-screen text or motion. |

Audio checks are skipped with a note if the file has no audio track; `caption_sync` is skipped if no `--captions` is given. A check that crashes on a file is listed under `skipped` with the error, and the rest of the report is still produced.

**Timeline input:** `--timeline` reads cut points from the first video track of an OpenTimelineIO JSON file (clip and gap durations; transitions are ignored), without needing the `opentimelineio` package. If the file can't be used, cutcheck notes it under `skipped` and falls back to scene detection, so a broken timeline never silently disables the cut checks.

**Speed:** a 3-minute 1080p video with continuous speech took 55 s on a laptop CPU (Whisper base 27 s, each ffmpeg pass 3–6 s), peak memory 364 MB.

Thresholds are keyword arguments on each check function (for example `black_frames.check(path, probe, min_duration=0.2)`). They aren't exposed as CLI flags yet.

## MCP server

`cutcheck mcp` starts a stdio MCP server with two tools:

- `verify_edit(video_path, captions_path?, profile?, timeline_path?, media_dir?)` returns the same JSON as `report.json`. Pass the OTIO timeline when there is one. Its description tells the agent how to fix each kind of finding.
- `list_checks()` returns each check's name, what its findings mean, and how to fix them.

Claude Code:

```sh
claude mcp add cutcheck -- uv --directory /absolute/path/to/cutcheck run python -m cutcheck mcp
```

Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "cutcheck": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/cutcheck", "run", "python", "-m", "cutcheck", "mcp"]
    }
  }
}
```

ffmpeg must be on the PATH that the client launches the server with.

## The agent loop

[examples/agent_loop.py](examples/agent_loop.py) is the demo above: render an OTIO timeline with ffmpeg, call cutcheck, turn every error into a timeline edit (drop the gap, drop the stray clip, shift the clip edge by `shift_s`, normalize the master to the measured target), and repeat until there are no errors. It's a plain script, not an LLM, to show that the findings carry enough evidence to act on. [examples/build_site.py](examples/build_site.py) builds the demo page from its output.

```sh
# Tears of Steel 720p (372 MB) from https://download.blender.org/demo/movies/ToS/
uv run python examples/agent_loop.py examples/tears_of_steel_botched.otio --source tears_of_steel_720p.mov --out loop
```

## How this would plug into an editing agent

1. The agent exports a cut, plus its SRT and OTIO timeline. The timeline matters most: cutcheck then reads the real cut list and checks mid-word cuts against the source media.
2. It calls `verify_edit`. Each error comes with a time and a concrete fix: `mid_word_cut` names the clip and edge to shift and by how much, `loudness` gives the LUFS gap, `flash_frames` gives the frames to delete.
3. The agent applies the fixes to its timeline and re-exports.
4. It calls `verify_edit` again and repeats until `summary.errors == 0`, then hands the cut and the review page to a human for the judgment calls (warnings, pacing, brand fit).

Not covered yet: brand fit (logo, colors, fonts), A/V sync drift, per-section loudness jumps, burned-in text.

## Tests

```sh
uv run python -m pytest
```

Fixtures are generated with ffmpeg at test time (`testsrc` + sine tone at ~-14 LUFS, 30 fps), in a temp folder with a space in its name. Each fixture has one planted defect: a 0.5 s black gap, a 2-frame flash, a 2 s silence, +6 dB loudness, a 2.5 s freeze, and a hard cut in the middle of a TTS-spoken word. Each test checks that the defect is found within ±1 frame and that the clean clip produces no warnings or errors. The mid-word test uses Windows SAPI, macOS `say` or `espeak`, and is skipped if none is available. Its ground-truth word position comes from silencedetect, not from Whisper. Parsers are also tested against captured ffmpeg 9.1 stderr in `tests/samples/`.

Real-footage results go in [eval/README.md](eval/README.md).
