"""
Notes about the user and chat memory: automatic and explicit notes, prompt injection, digests, file purposes, cleanup.
"""
from tests.conftest import run_chat


async def _notes(c):
    return (await c.get("/api/me/notes")).json()


async def test_notes_are_learned_and_used(stack, user):
    async with stack.client(user["token"]) as c:
        await c.delete("/api/me/notes")
        chat_id, _ = await run_chat(c, "I run logistics at ACME", settle=1.5)
        assert [n["origin"] for n in (await _notes(c))["notes"]] == ["auto"]
        _, messages = await run_chat(c, "Please remember that I want German", chat_id, settle=1.0)
        assert [m["name"] for m in messages if m["role"] == "tool"] == ["remember"]
        contents = [n["content"] for n in (await _notes(c))["notes"]]
        assert "Prefers answers in German." in contents
        assert (await c.post("/api/me/notes", json={"content": "prefers answers in german"})).status_code == 400
        await run_chat(c, "hello")
    last = [r for r in await stack.model_requests() if r["stream"]][-1]
    assert "Prefers answers in German." in last["system"] and "remember" in last["tools"]


async def test_remember_this_and_auto_off(stack, user):
    async with stack.client(user["token"]) as c:
        _, messages = await run_chat(c, "something")
        answer = [m for m in messages if m["role"] == "assistant"][-1]
        added = (await c.post("/api/me/notes/from-message", json={"message_id": answer["id"]})).json()
        assert [n["content"] for n in added] == ["Likes short answers."]
        await c.put("/api/me/notes/preferences", json={"auto": False})
        before = len((await _notes(c))["notes"])
        await run_chat(c, "more logistics talk", settle=1.0)
        assert len((await _notes(c))["notes"]) == before
        await c.put("/api/me/notes/preferences", json={"auto": True})


async def test_notes_are_private(stack, admin, user):
    async with stack.client(admin["token"]) as c:
        assert all("German" not in n["content"] for n in (await _notes(c))["notes"])


async def test_chat_digest_and_file_purpose(stack, user):
    async with stack.client(user["token"]) as c:
        await c.delete("/api/me/memory")
        chat_id, _ = await run_chat(c, "make the Q4 report", settle=2.5)
        events = (await c.get("/api/me/memory")).json()["events"]
        kinds = {e["kind"]: e for e in events}
        assert "Q4 cost report" in kinds["chat"]["body"]
        assert kinds["file"]["subject"].startswith("Q4 costs") and "requested by the user" in kinds["file"]["body"]
        await run_chat(c, "hi again")
        last = [r for r in await stack.model_requests() if r["stream"]][-1]
        assert "Your recent conversations" in last["system"]
        await c.delete(f"/api/chats/{chat_id}")
        assert not [e for e in (await c.get("/api/me/memory")).json()["events"] if e["kind"] in ("chat", "file") and "Q4" in e["body"]]
