"""Read-only MCP tools. No model keys, camera URLs or write methods are accepted."""

from __future__ import annotations

import hashlib
import logging
import os
import re
from typing import Any

import httpx
from mcp.server import MCPServer

from .geometry import TARGETS
from .transport import origin

type Record = dict[str, Any]


class CatalogReader:
    def __init__(self, port: int):
        self.base = origin(port)

    def query(self, path: str, params: dict[str, str], check_media: bool = False) -> dict[str, Any]:
        with httpx.Client(
            base_url=self.base, timeout=6, follow_redirects=False, trust_env=False
        ) as client:
            try:
                session = client.get("/api/session")
                if session.status_code != 200 or session.json().get("role") != "viewer":
                    return {"error": "viewer_unavailable"}
                result = client.get("/api/" + path, params=params)
                if result.status_code == 404:
                    return {"error": "not_found"}
                if result.status_code != 200:
                    return {"error": "catalog_unavailable"}
                data: Record = result.json()
                if check_media:
                    digest = data["event"]["clip"]
                    if not re.fullmatch("[a-f0-9]{64}", digest):
                        return {"error": "invalid_reference"}
                    with client.stream("GET", "/api/media/" + digest) as media:
                        if media.status_code != 200 or media.headers.get("Content-Type") != "video/mp4":
                            return {"error": "media_unavailable"}
                        content = hashlib.sha256()
                        size = 0
                        for block in media.iter_bytes(65536):
                            size += len(block)
                            if size > 8388608:
                                return {"error": "size_limit"}
                            content.update(block)
                        if content.hexdigest() != digest:
                            return {"error": "integrity_failed"}
                        data["verifiedBytes"] = size
                return data
            except (httpx.HTTPError, ValueError, TypeError, KeyError):
                return {"error": "worker_unavailable"}

    def link(self, batch: str, event_id: str) -> str:
        if not re.fullmatch("[a-f0-9]{64}", batch) or not re.fullmatch("[a-f0-9]{16}", event_id):
            raise ValueError("Malformed local reference")
        return self.base + "/?batch=" + batch + "&event=" + event_id


def server(port: int = 6216) -> MCPServer:
    client = CatalogReader(port)
    instance = MCPServer("VisionLedger")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    @instance.tool()
    def search_crossings(
        kind: str = "", line: str = "", from_ms: int = 0, to_ms: int = 20000, limit: int = 10
    ) -> dict[str, Any]:
        """Find synthetic carton, tote or drum crossings. Offsets use [from_ms,to_ms) per recording."""
        if (kind and kind not in TARGETS) or (line and not re.fullmatch("[a-z][a-z0-9-]{1,24}", line)):
            return {"error": "invalid_filter"}
        if not 0 <= from_ms < to_ms <= 3600000 or not 1 <= limit <= 50:
            return {"error": "invalid_window"}
        filters = {"fromMs": str(from_ms), "toMs": str(to_ms), "limit": str(limit)}
        if line:
            filters["code"] = line
        if kind:
            filters["kind"] = kind
        data = client.query("events", filters)
        if "error" in data:
            return data
        batch = data["batch"]
        return {
            "batch": batch,
            "synthetic": True,
            "matches": [
                {
                    "id": r["id"],
                    "kind": r["kind"],
                    "line": r["code"],
                    "offsetMs": r["atMs"],
                    "review": r["mark"],
                    "evidence": client.link(batch, r["id"]),
                }
                for r in data["events"]
            ],
        }

    @instance.tool()
    def inspect_crossing(batch: str, event_id: str) -> dict[str, Any]:
        """Read one frozen crossing, verify its clip and return timestamps plus an exact local viewer link."""
        if not re.fullmatch("[a-f0-9]{64}", batch) or not re.fullmatch("[a-f0-9]{16}", event_id):
            return {"error": "invalid_reference"}
        data = client.query("events/" + event_id, {"batch": batch}, check_media=True)
        if "error" in data:
            return data
        ev = data["event"]
        if ev["id"] != event_id or data["batch"] != batch:
            return {"error": "incorrect_reference"}
        return {
            "synthetic": True,
            "id": event_id,
            "batch": batch,
            "line": ev["code"],
            "kind": ev["kind"],
            "review": ev["mark"],
            "sourceFrame": ev["frame"],
            "offsetMs": ev["atMs"],
            "sourceUtcMs": data["source"]["startUtc"] + ev["atMs"],
            "clipIntervalMs": [ev["fromMs"], ev["toMs"]],
            "clipSeekMs": ev["atMs"] - ev["fromMs"],
            "clipSha256": ev["clip"],
            "verifiedBytes": data["verifiedBytes"],
            "evidence": client.link(batch, event_id),
        }

    return instance


if __name__ == "__main__":
    server(int(os.environ.get("VISIONLEDGER_PORT", "6216"))).run(transport="stdio")
