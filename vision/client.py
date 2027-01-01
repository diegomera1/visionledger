"""Exercise the actual local MCP stdio server in another process."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from mcp import ClientSession, types
from mcp.client.stdio import StdioServerParameters, stdio_client

from .geometry import TARGETS
from .transport import origin


@asynccontextmanager
async def connect(port: int = 6216) -> AsyncIterator[ClientSession]:
    origin(port)
    settings = StdioServerParameters(
        command=sys.executable,
        args=["-m", "vision.tools"],
        cwd=Path(__file__).resolve().parents[1],
        env={"VISIONLEDGER_PORT": str(port)},
    )
    async with stdio_client(settings) as (reader, writer), ClientSession(reader, writer) as session:
        await session.initialize()
        yield session


async def call(session: ClientSession, method: str, params: dict[str, Any]) -> dict[str, Any]:
    res = await session.call_tool(method, params, read_timeout_seconds=20)
    if not isinstance(res, types.CallToolResult) or res.is_error or res.structured_content is None:
        raise ValueError("Expected a structured MCP response")
    return dict(res.structured_content)


async def demo(port: int, kind: str, line: str, start: int, end: int, verify_all: bool) -> None:
    async with connect(port) as session:
        capabilities = {item.name for item in (await session.list_tools()).tools}
        if capabilities != {"search_crossings", "inspect_crossing"}:
            raise RuntimeError("Unexpected MCP capability")
        page = await call(
            session,
            "search_crossings",
            {"kind": kind, "line": line, "from_ms": start, "to_ms": end, "limit": 50},
        )
        if "error" in page:
            raise RuntimeError(page["error"])
        matches = page["matches"]
        print("Matches", len(matches))
        if not matches:
            return
        seen: set[str] = set()
        for hit in matches if verify_all else matches[:1]:
            record = await call(
                session, "inspect_crossing", {"event_id": hit["id"], "batch": page["batch"]}
            )
            if "error" in record:
                raise RuntimeError(record["error"])
            if (
                hit["id"] in seen
                or hit["offsetMs"] != record["offsetMs"]
                or hit["kind"] != record["kind"]
                or record["evidence"] != hit["evidence"]
                or record["verifiedBytes"] <= 0
            ):
                raise RuntimeError("Mismatched evidence link")
            if not seen:
                print(json.dumps(record, indent=2))
            seen.add(record["id"])
        print("Verified", len(seen), "clip references via MCP")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--test", action="store_true")
    p.add_argument("--kind", choices=TARGETS, default="")
    p.add_argument("--line", default="")
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--end", type=int, default=20000)
    p.add_argument("--all", action="store_true")
    args = p.parse_args()
    asyncio.run(demo(6416 if args.test else 6216, args.kind, args.line, args.start, args.end, args.all))


if __name__ == "__main__":
    main()
