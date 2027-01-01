"""Build synthetic assets, start Wrangler locally, import and stop the child on exit."""

from __future__ import annotations

import argparse
import os
import secrets
import signal
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path
from types import FrameType

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from vision.build import bundle  # noqa: E402
from vision.transport import import_bundle, local_token, origin  # noqa: E402


def ending(number: int, frame: FrameType | None) -> None:
    # A parent shell and a process supervisor can both forward termination.
    # Finish teardown once even if a second signal arrives during cleanup.
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    raise SystemExit(0)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    port = 6416 if args.test else 6216
    base = origin(port)
    work = ROOT / ".local"
    work.mkdir(exist_ok=True)
    (ROOT / "dist").mkdir(exist_ok=True)
    with socket.socket() as check:
        check.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        check.bind(("127.0.0.1", port))
    folder = bundle()
    path = ROOT / ".dev.vars"
    if not path.exists():
        raw = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(raw, "w", encoding="utf-8") as private:
            private.write("INGEST_TOKEN=" + secrets.token_hex(32) + "\n")
    token = local_token(path)
    env = {**os.environ, "WRANGLER_SEND_METRICS": "false", "WRANGLER_HIDE_BANNER": "true"}
    for key in ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_KEY", "CLOUDFLARE_API_TOKEN"):
        env.pop(key, None)
    cli = str(ROOT / "node_modules/.bin/wrangler")
    signal.signal(signal.SIGTERM, ending)
    signal.signal(signal.SIGINT, ending)
    with ExitStack() as stack:
        state = (
            stack.enter_context(tempfile.TemporaryDirectory(dir=work, prefix="test-"))
            if args.test
            else str(work / "state")
        )
        storage = ["--local", "--persist-to", state]
        log = stack.enter_context((work / f"worker-{port}.log").open("w", encoding="utf-8"))
        subprocess.run(
            [cli, "d1", "migrations", "apply", "DB", "--force", *storage],
            env=env,
            cwd=ROOT,
            stdout=log,
            stderr=log,
            stdin=subprocess.DEVNULL,
            check=True,
            timeout=75,
        )
        process = subprocess.Popen(
            [
                cli,
                "dev",
                *storage,
                "--ip",
                "127.0.0.1",
                "--port",
                str(port),
                "--inspector-port",
                str(port + 3100),
                "--no-show-interactive-dev-session",
            ],
            env=env,
            cwd=ROOT,
            stdout=log,
            stderr=log,
            start_new_session=not args.test,
        )
        try:
            with httpx.Client(trust_env=False, timeout=1) as http:
                for _ in range(225):
                    if process.poll() is not None:
                        raise RuntimeError("Worker failed to start. Inspect the local log.")
                    try:
                        res = http.get(base + "/api/health")
                        if res.status_code == 200 and res.json().get("service") == "visionledger":
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.2)
                else:
                    raise TimeoutError("No loopback response")
            result = import_bundle(folder, port, token)
            print(
                "VisionLedger",
                base,
                "· indexed",
                result["events"],
                "events · batch",
                result["batch"][:12],
                flush=True,
            )
            if process.wait() != 0:
                raise RuntimeError("Local Worker stopped unexpectedly")
        finally:
            if process.poll() is None:
                if args.test:
                    process.terminate()
                else:
                    os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    if args.test:
                        process.kill()
                    else:
                        os.killpg(process.pid, signal.SIGKILL)
                    process.wait()


if __name__ == "__main__":
    main()
