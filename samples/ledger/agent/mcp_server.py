"""Ledger tools as a local stdio MCP server (server name "ledger").

claude -p starts this process through ledger-mcp.json. The hospital scope and
the log tags come only from environment variables that app.py sets on the
claude subprocess: LEDGER_USER_ID, LEDGER_SESSION_ID, LEDGER_TURN_ID. Nothing
the model sends can change them.
"""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp.server.mcpserver import MCPServer  # noqa: E402  (mcp 2.x; FastMCP in 1.x)

from agent import tools  # noqa: E402

mcp = MCPServer("ledger")

# When no turn is given (e.g. Rook's grader connecting directly), each server process is its
# own turn, so run_sql's per-turn retry limit resets for every new connection.
_PROCESS_TURN = f"mcp-{uuid.uuid4().hex[:12]}"


def _ctx() -> tools.ToolContext:
    user = os.environ.get("LEDGER_USER_ID", "")
    if not user:
        raise RuntimeError("LEDGER_USER_ID is not set; refusing to run without a user scope.")
    return tools.ToolContext(session_id=os.environ.get("LEDGER_SESSION_ID", "mcp-unknown"),
                             turn_id=os.environ.get("LEDGER_TURN_ID") or _PROCESS_TURN, user_id=user)


def _desc(name: str) -> str:
    return next(t["description"] for t in tools.TOOL_SPECS if t["name"] == name)


@mcp.tool(description=_desc("top_vendors"))
def top_vendors(n: int = 5, period: str = "last_12_months", category: str | None = None) -> dict:
    return tools.execute("top_vendors", {"n": n, "period": period, "category": category}, _ctx())


@mcp.tool(description=_desc("spend_by_category"))
def spend_by_category(period: str = "last_12_months", service_line: str | None = None) -> dict:
    return tools.execute("spend_by_category", {"period": period, "service_line": service_line}, _ctx())


@mcp.tool(description=_desc("spend_trend"))
def spend_trend(vendor_or_category: str, months: int = 12) -> dict:
    return tools.execute("spend_trend", {"vendor_or_category": vendor_or_category, "months": months}, _ctx())


@mcp.tool(description=_desc("get_indicator"))
def get_indicator(metric: str = "growth_pct", category: str | None = None, sort: str = "desc", limit: int = 10) -> dict:
    return tools.execute("get_indicator", {"metric": metric, "category": category, "sort": sort, "limit": limit}, _ctx())


@mcp.tool(description=_desc("run_sql"))
def run_sql(query: str) -> dict:
    return tools.execute("run_sql", {"query": query}, _ctx())


def write_config(path: Path | None = None) -> Path:
    """Write ledger-mcp.json pointing claude at this server with this venv's Python."""
    import json

    path = path or ROOT / "ledger-mcp.json"
    cfg = {"mcpServers": {"ledger": {"type": "stdio", "command": sys.executable,
                                     "args": [str(Path(__file__).resolve())]}}}
    path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    mcp.run()
