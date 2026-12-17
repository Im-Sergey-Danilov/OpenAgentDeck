"""
Test stack: resets a dedicated test database, then runs the real application plus fake model and MCP servers as
subprocesses, and offers HTTP helpers and signed-in users to the tests.
"""
import asyncio
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import asyncpg
import httpx
import pytest

BACKEND = Path(__file__).resolve().parents[1]
DATABASE_URL = os.environ.get("AUI_TEST_DATABASE_URL", "postgresql+asyncpg://aui:aui@localhost:55432/aui_test")
REDIS_URL = os.environ.get("AUI_TEST_REDIS_URL", "redis://localhost:56379/15")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def _reset_database() -> None:
    name = DATABASE_URL.rsplit("/", 1)[-1]
    if not name.endswith("_test"):
        raise RuntimeError(f"Refusing to wipe database '{name}': test databases must end with _test")
    admin_dsn = DATABASE_URL.replace("+asyncpg", "").rsplit("/", 1)[0] + "/postgres"
    connection = await asyncpg.connect(admin_dsn)
    await connection.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    await connection.execute(f'CREATE DATABASE "{name}"')
    await connection.close()
    connection = await asyncpg.connect(DATABASE_URL.replace("+asyncpg", ""))
    await connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
    await connection.close()


def _serve(target: str, port: int, env: dict, log: Path, app_dir: Path) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "--app-dir", str(app_dir), target, "--port", str(port)],
        cwd=BACKEND, env=env, stdout=log.open("w"), stderr=subprocess.STDOUT)


def _wait(url: str, process: subprocess.Popen, log: Path, seconds: float = 30) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"{url} exited:\n{log.read_text()[-3000:]}")
        try:
            httpx.get(url, timeout=1)
            return
        except httpx.HTTPError:
            time.sleep(0.3)
    raise RuntimeError(f"{url} did not start:\n{log.read_text()[-3000:]}")


class Stack:
    def __init__(self, base: str, llm: str, mcp: str):
        self.base, self.llm, self.mcp = base, llm, mcp

    def client(self, token: str | None = None) -> httpx.AsyncClient:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return httpx.AsyncClient(base_url=self.base, headers=headers, timeout=30)

    async def model_requests(self) -> list[dict]:
        async with httpx.AsyncClient() as c:
            return (await c.get(f"{self.llm}/requests")).json()


@pytest.fixture(scope="session")
def stack():
    asyncio.run(_reset_database())
    workdir = Path(tempfile.mkdtemp(prefix="aui-tests-"))
    env = {**os.environ, "AUI_DATABASE_URL": DATABASE_URL, "AUI_REDIS_URL": REDIS_URL, "AUI_DATA_DIR": str(workdir / "data"),
           "AUI_JWT_SECRET": "test-secret-test-secret-test-secret-00", "AUI_VAULT_MASTER_KEY": "test-vault-key-test-vault-key-0000"}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env, check=True,
                   capture_output=True)
    ports = {name: _free_port() for name in ("app", "llm", "mcp")}
    fakes = BACKEND / "tests" / "fakes"
    processes = [
        (_serve("fake_llm:app", ports["llm"], env, workdir / "llm.log", fakes), f"http://127.0.0.1:{ports['llm']}/v1/models", workdir / "llm.log"),
        (_serve("fake_mcp:app", ports["mcp"], env, workdir / "mcp.log", fakes), f"http://127.0.0.1:{ports['mcp']}/docs", workdir / "mcp.log"),
        (_serve("app.main:app", ports["app"], env, workdir / "app.log", BACKEND), f"http://127.0.0.1:{ports['app']}/api/config", workdir / "app.log"),
    ]
    try:
        for process, url, log in processes:
            _wait(url, process, log)
        yield Stack(f"http://127.0.0.1:{ports['app']}", f"http://127.0.0.1:{ports['llm']}", f"http://127.0.0.1:{ports['mcp']}/mcp")
    finally:
        for process, _, _ in processes:
            process.terminate()
        for process, _, _ in processes:
            process.wait(timeout=10)


async def _register(stack: Stack, email: str, name: str) -> dict:
    async with stack.client() as c:
        response = await c.post("/api/auth/register", json={"email": email, "name": name, "password": "password123"})
        response.raise_for_status()
        return response.json()


@pytest.fixture(scope="session")
async def admin(stack):
    data = await _register(stack, "admin@example.com", "Admin")
    async with stack.client(data["token"]) as c:
        (await c.post("/api/admin/providers", json={"name": "Fake", "kind": "vllm", "base_url": f"{stack.llm}/v1"})).raise_for_status()
    return data


@pytest.fixture(scope="session")
async def user(stack, admin):
    data = await _register(stack, "user@example.com", "Uma User")
    async with stack.client(admin["token"]) as c:
        (await c.patch(f"/api/admin/users/{data['user']['id']}", json={"role": "user"})).raise_for_status()
    return data


async def run_chat(c: httpx.AsyncClient, text: str, chat_id: str | None = None, settle: float = 0.0) -> tuple[str, list[dict]]:
    if not chat_id:
        chat_id = (await c.post("/api/chats", json={})).json()["id"]
        await c.patch(f"/api/chats/{chat_id}", json={"auto_approve": True})
    response = await c.post(f"/api/chats/{chat_id}/messages", json={"content": text})
    assert response.status_code < 400, f"sending failed: {response.status_code} {response.text}"
    for _ in range(100):
        await asyncio.sleep(0.2)
        messages = (await c.get(f"/api/chats/{chat_id}/messages")).json()
        if messages and all(m["status"] not in ("running", "waiting") for m in messages):
            await asyncio.sleep(settle)
            return chat_id, messages
    raise AssertionError("run did not finish")
