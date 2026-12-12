"""stdio MCP server exposing verify_edit and list_checks to an editing agent."""
from pathlib import Path
from typing import Any

import anyio
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from cutcheck.report import CHECKS, run

server = MCPServer(
    "cutcheck",
    instructions="QA for an exported video edit. After every export, call verify_edit on the file. Fix every error "
                 "(severity=error) using each finding's message and evidence, re-export, and call verify_edit again until "
                 "summary.errors is 0. Warnings are worth fixing; info findings are context only.",
)


@server.tool(description=(
    "Run all QA checks on an exported video and return the report: summary {errors, warnings, score 0-100}, findings "
    "[{check, severity, start_s, end_s, message, evidence}], skipped checks, and timings. Fixes by check: "
    "black_frames -> remove the black gap at start_s..end_s or extend a neighbouring clip over it; "
    "frozen_frames -> replace or trim the stalled clip at start_s..end_s; "
    "flash_frames -> error: delete the 1-2 stray frames so the neighbouring shots meet; warn (many short shots): flicker, check by eye; "
    "dead_air -> tighten the cut across the silence or add music/room tone; "
    "loudness -> apply gain of (target_lufs - integrated_lufs) dB, and add a limiter if true peak > -1 dBTP; "
    "mid_word_cut -> error: move the cut to evidence.suggested_cut_s (the nearest word boundary); warn: listen first, may be timing noise; "
    "caption_sync -> retime the cue to the speech or fix its text, split long lines, merge or extend short cues; "
    "pacing -> for a reels shot over 8 s, add a cut or B-roll. "
    "Paths must be absolute. Captions are SRT. profile is 'reels' (default) or 'youtube'. Takes roughly 0.5-1x the "
    "video duration on CPU because of speech transcription."))
async def verify_edit(video_path: str, captions_path: str | None = None, profile: str = "reels") -> dict[str, Any]:
    for label, p in (("video_path", video_path), ("captions_path", captions_path)):
        if p is not None and not Path(p).is_file():
            raise ToolError(f"{label} does not exist: {p}")
    if profile not in ("reels", "youtube"):
        raise ToolError("profile must be 'reels' or 'youtube'")
    try:
        return await anyio.to_thread.run_sync(run, video_path, captions_path, None, profile)
    except Exception as e:  # unreadable file, missing ffmpeg: tell the agent why
        raise ToolError(f"{type(e).__name__}: {e}") from e


@server.tool(description="List the checks verify_edit runs, with what each finding means and how to fix it.")
def list_checks() -> dict[str, str]:
    return CHECKS


def serve() -> None:
    server.run("stdio")
