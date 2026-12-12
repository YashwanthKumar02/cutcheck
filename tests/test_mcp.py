"""Talk to `cutcheck mcp` over real stdio, as Claude Code would."""
import sys

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def _call(video):
    params = StdioServerParameters(command=sys.executable, args=["-m", "cutcheck", "mcp"])
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        names = {t.name for t in (await s.list_tools()).tools}
        checks = await s.call_tool("list_checks", {})
        report = await s.call_tool("verify_edit", {"video_path": str(video)})
        missing = await s.call_tool("verify_edit", {"video_path": "/no/such file.mp4"})
        return names, checks, report, missing


def test_mcp_stdio(videos):
    names, checks, report, missing = anyio.run(_call, videos["flash"])
    assert names == {"verify_edit", "list_checks"}
    assert "mid_word_cut" in checks.structured_content
    assert report.structured_content["summary"]["errors"] == 1
    assert missing.is_error
