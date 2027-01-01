"""An allowlisted loopback client for content-addressed imports and reads."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import httpx

from .media import digest
from .proof import checked


def origin(port: int = 6216) -> str:
    if port not in (6216, 6416):
        raise ValueError("Only the local studio and isolated tests are supported")
    return f"http://127.0.0.1:{port}"


def import_bundle(folder: Path, port: int, token: str) -> dict[str, Any]:
    content = (folder / "manifest.json").read_bytes()
    manifest = json.loads(content)
    expected = digest(folder / "manifest.json")
    files = {(r["source"], ".mp4") for r in manifest["recordings"]}
    for row in manifest["events"]:
        files.add((row["clip"], ".mp4"))
        files.add((row["still"], ".jpg"))
    with httpx.Client(base_url=origin(port), timeout=15, trust_env=False, follow_redirects=False) as http:
        headers = {"Authorization": "Bearer " + token}
        for key, suffix in sorted(files):
            file = checked(folder, key, suffix)
            mime = "image/jpeg" if suffix == ".jpg" else "video/mp4"
            response = http.put(
                "/api/ingest/media/" + key,
                content=file.read_bytes(),
                headers={**headers, "Content-Type": mime},
            )
            if response.status_code != 201 or response.json().get("key") != key:
                raise RuntimeError(f"Media staging failed with HTTP {response.status_code}")
        res = http.post(
            "/api/ingest/batch", content=content, headers={**headers, "Content-Type": "application/json"}
        )
        if res.status_code not in (200, 201):
            raise RuntimeError(f"Catalog import failed with HTTP {res.status_code}")
        result: dict[str, Any] = res.json()
        if result.get("batch") != expected or result.get("events") != len(manifest["events"]):
            raise ValueError("Catalog differs from the local manifest")
        return result


def local_token(file: Path) -> str:
    if file.is_symlink():
        raise ValueError("Expected a private local settings file")
    match = re.search(r"^INGEST_TOKEN=([0-9a-f]{64})$", file.read_text(encoding="utf-8"), re.MULTILINE)
    if not match:
        raise ValueError("The generated ingest key is unavailable")
    return match[1]
