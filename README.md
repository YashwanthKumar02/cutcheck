# cutcheck

cutcheck checks an exported video edit for glitches (black, frozen and flash frames), dead air, loudness, cuts that land mid-word, caption sync and pacing, and returns a timestamped report that an editing agent or a person can act on.

![Review page on a synthetic demo clip with planted defects](docs/review.png)
<sub>Review page for a synthetic demo clip (planted mid-word cut, flash frame, black gap, bad captions). A GIF from real footage goes here.</sub>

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

On Windows machines with Smart App Control, the generated `cutcheck.exe` launcher can be blocked. Use `uv run python -m cutcheck ...` instead; it behaves the same.

```
cutcheck check <video> [--captions file.srt] [--timeline file.otio] [--profile reels|youtube] [--out report.json]
```

- Exit code 1 if there is any error-severity finding, 0 otherwise, 2 if the input can't be read (missing, corrupt or truncated file, no video stream, bad report) or ffmpeg is missing. A pipeline can tell "broken file" from "edit has errors".
- `report.json`: `{video, probe, profile, cuts, summary: {errors, warnings, score}, findings: [...], skipped: [...], timings_ms}`.
- Each finding: `{check, severity: error|warn|info, start_s, end_s, message, evidence}`.
- Terminal timecodes are `mm:ss.ff`, where `ff` is the frame number within the second.
- **Score** = `max(0, 100 - 15 × errors - 5 × warnings)`. Info findings don't count.

## Checks and their limits

| Check | How | Severity | Limits |
|---|---|---|---|
| `black_frames` | ffmpeg `blackdetect` (≥0.1 s, pix_th 0.10, pic_th 0.98) | error; info if it runs to the end (fade-out) | Very dark but intended shots (night scenes) can trip it; raise `pixel_threshold`. |
| `frozen_frames` | ffmpeg `freezedetect` (-60 dB, ≥1 s) | warn; info if >2 s with speech underneath (likely a hold) | Static shots (slides, locked-off talking head with little motion) look frozen. Freezes mostly inside a black gap are dropped, since `black_frames` already reports them. |
| `flash_frames` | Cuts from `select='gt(scene,0.3)',showinfo`; shots under 3 frames with a cut on both sides | error; a run of 3+ short shots in a row is one warn ("flicker, strobe or fast motion") | Scene detection only sees hard cuts: dissolves and fades are missed (tested). Flicker and strobes register as many cuts (tested: a 6 Hz brightness strobe gave 73 false cuts, now collapsed into one warning). Fast pans and heavy noise gave no false cuts in testing. Cuts in the first 0.1 s are ignored. Pass `--timeline` to use the edit's real cut list. |
| `dead_air` | ffmpeg `silencedetect` (-35 dB, ≥0.7 s), ignoring the first and last 0.3 s | warn | Quiet room tone above -35 dB is not "silent". A music bed hides dead air in the voice track. |
| `loudness` | ffmpeg `ebur128=peak=true`: integrated LUFS and true peak | warn outside -14 LUFS ±2 (both profiles); error if true peak > -1 dBTP | Whole-file measurement only; no per-section loudness jumps. |
| `mid_word_cut` | faster-whisper word timestamps, shifted +150 ms and snapped to measured pauses; a cut more than 80 ms inside a word is flagged | error if ≥150 ms inside the word, warn if 80–150 ms; the nearest boundary is the suggested cut | Whisper places word boundaries early (measured mean -150 ms, sd ~85 ms), hence the shift. [eval/mid_word_bench.py](eval/mid_word_bench.py) on gapless synthetic speech (66 words, base model): 62/66 mid-word cuts flagged (49 as error); 13/62 clean boundary cuts falsely flagged (3 as error). With the spec's original rule (no shift, 40 ms margin) 28/30 clean cuts were false alarms. One TTS voice, no music: re-measure on real exports. Music and heavy noise cause misreads and missing words. |
| `caption_sync` | SRT only (UTF-8, falls back to Windows-1252): backwards cues, cues after the video ends, overlapping cues, cues under 0.7 s, lines over 42 chars, cue text matching under 50% of the words heard (fuzzy, ±0.3 s window) | warn | The text check depends on Whisper. With no speech detected at all it's skipped rather than flagging every cue. A file with no parseable cues (empty, WebVTT) is one warning. Burned-in captions aren't read (no OCR). |
| `pacing` | Shot lengths from the cut list; reels: is there a cut or caption cue in the first 3 s | info; warn for a reels shot over 8 s | "Hook" only knows cuts and SRT cues, not on-screen text or motion. |

Audio checks are skipped with a note if the file has no audio track; `caption_sync` is skipped if no `--captions` is given. A check that crashes on a file is listed under `skipped` with the error, and the rest of the report is still produced.

**Timeline input:** `--timeline` reads cut points from the first video track of an OpenTimelineIO JSON file (clip and gap durations; transitions are ignored), without needing the `opentimelineio` package. If the file can't be used, cutcheck notes it under `skipped` and falls back to scene detection, so a broken timeline never silently disables the cut checks.

**Speed:** a 3-minute 1080p video with continuous speech took 55 s on a laptop CPU (Whisper base 27 s, each ffmpeg pass 3–6 s), peak memory 364 MB.

Thresholds are keyword arguments on each check function (for example `black_frames.check(path, probe, min_duration=0.2)`). They aren't exposed as CLI flags yet.

## MCP server

`cutcheck mcp` starts a stdio MCP server with two tools:

- `verify_edit(video_path, captions_path?, profile?)` returns the same JSON as `report.json`. Its description tells the agent how to fix each kind of finding.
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

## How this would plug into an editing agent

1. The agent exports a cut (and its SRT and OTIO, if it has them).
2. It calls `verify_edit`. Each error comes with a time and a concrete fix: `mid_word_cut` gives `suggested_cut_s`, `loudness` gives the LUFS gap, `flash_frames` gives the frames to delete.
3. The agent applies the fixes to its timeline and re-exports.
4. It calls `verify_edit` again and repeats until `summary.errors == 0`, then hands the cut and the review page to a human for the judgment calls (warnings, pacing, brand fit).

Not covered yet: brand fit (logo, colors, fonts), A/V sync drift, per-section loudness jumps, burned-in text.

## Tests

```sh
uv run python -m pytest
```

Fixtures are generated with ffmpeg at test time (`testsrc` + sine tone at ~-14 LUFS, 30 fps), in a temp folder with a space in its name. Each fixture has one planted defect: a 0.5 s black gap, a 2-frame flash, a 2 s silence, +6 dB loudness, a 2.5 s freeze, and a hard cut in the middle of a TTS-spoken word. Each test checks that the defect is found within ±1 frame and that the clean clip produces no warnings or errors. The mid-word test uses Windows SAPI, macOS `say` or `espeak`, and is skipped if none is available. Its ground-truth word position comes from silencedetect, not from Whisper. Parsers are also tested against captured ffmpeg 9.1 stderr in `tests/samples/`.

Real-footage results go in [eval/README.md](eval/README.md).
