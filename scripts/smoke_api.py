"""Exercise actual loopback HTTP, including a recommit-free restart."""

import argparse
import os
import socket
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.parse import urlsplit
from uuid import uuid4

import httpx

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "synthetic_data/documents"


def wait_ready(client: httpx.Client, limit: float = 75) -> None:
    end = monotonic() + limit
    while monotonic() < end:
        try:
            if client.get("/ready", timeout=2).is_success:
                client.get("/health").raise_for_status()
                return
        except httpx.TransportError:
            pass
        sleep(0.25)
    raise RuntimeError("HTTP application did not become ready")


@contextmanager
def launch(state: Path, port: int) -> Iterator[None]:
    env = {
        **os.environ,
        "CLAIMFLOW_MODE": "offline",
        "CLAIMFLOW_RETRIEVAL": "fixture",
        "CLAIMFLOW_STATE_ROOT": str(state),
        "CLAIMFLOW_PORT": str(port),
        "CLAIMFLOW_BIND": "127.0.0.1",
        "CLAIMFLOW_MCP_TIMEOUT": "15",
    }
    with subprocess.Popen([sys.executable, "-m", "app.api"], cwd=ROOT, env=env) as process:
        try:
            yield
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def approve(client: httpx.Client) -> str:
    wait_ready(client)
    response = client.post("/sessions", json={"member_id": "CF-MEMBER-VEXA"})
    assert response.status_code == 201, response.status_code
    session = "/sessions/" + response.json()["session_id"]
    receipt = uuid4().hex.upper()
    for filename in ("CF-DOC-VEXA-RECEIPT.json", "CF-DOC-VEXA-ATTEND.json"):
        body = (DATA / filename).read_bytes().replace(b"CF-RECEIPT-VEXA-A", receipt.encode())
        result = client.post(
            session + "/documents", content=body, headers={"Content-Type": "application/json"}
        )
        result.raise_for_status()
        assert result.json()["session"]["decision"] is None
    result = client.post(session + "/messages", json={"confirm_member": True})
    result.raise_for_status()
    assert result.json()["session"]["decision"] == {
        "outcome": "APPROVED",
        "currency": "XCU",
        "amount": "112.80",
    }
    trace = client.get(session + "/trace").json()
    assert any(stage["node"] == "gate" for stage in trace["turns"][-1]["stages"])
    return session


def resume(client: httpx.Client, session: str) -> None:
    wait_ready(client)
    result = client.get(session)
    result.raise_for_status()
    assert result.json()["decision"]["amount"] == "112.80"
    result = client.post(session + "/messages", json={"message": "Por que o valor não é integral?"})
    result.raise_for_status()
    assert "13%" in result.json()["turn"]["answer"]
    assert result.json()["turn"]["citations"] == ["CF-P-CHARTER/finances"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url")
    parser.add_argument("--compose-project")
    args = parser.parse_args()
    if args.base_url:
        url = urlsplit(args.base_url)
        if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}:
            parser.error("Use a loopback HTTP URL")
        with httpx.Client(base_url=args.base_url, timeout=35, trust_env=False) as client:
            session = approve(client)
            if args.compose_project:
                subprocess.run(
                    ["docker", "compose", "-p", args.compose_project, "restart", "claimflow"],
                    cwd=ROOT,
                    check=True,
                    timeout=90,
                )
                resume(client, session)
    else:
        local = ROOT / ".local"
        local.mkdir(exist_ok=True)
        port = free_port()
        with (
            TemporaryDirectory(dir=local, prefix="http-smoke-") as directory,
            httpx.Client(
                base_url=f"http://127.0.0.1:{port}",
                timeout=35,
                trust_env=False,
            ) as client,
        ):
            with launch(Path(directory), port):
                session = approve(client)
            with launch(Path(directory), port):
                resume(client, session)
    print("HTTP health, readiness, upload, decision authorization and trace passed.")
    if not args.base_url or args.compose_project:
        print("SQLite session, decision and follow-up survived a process restart.")


if __name__ == "__main__":
    main()
