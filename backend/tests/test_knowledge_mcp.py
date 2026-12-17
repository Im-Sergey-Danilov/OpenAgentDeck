"""
Knowledge bases (indexing, search, sharing rules, agent tool) and MCP servers as integrations.
"""
import asyncio

from tests.conftest import run_chat

POLICY = ("ACME travel policy.\n\nHotel costs are reimbursed up to 150 euros per night.\n\n"
          "The daily meal allowance is 28 euros.\n\n") * 5


async def test_knowledge_base_flow(stack, admin, user):
    async with stack.client(admin["token"]) as c:
        base = (await c.post("/api/knowledge", json={"name": "HR", "description": "Travel rules", "visibility": "public"})).json()
        upload = await c.post(f"/api/knowledge/{base['id']}/files", files={"file": ("travel.txt", POLICY.encode(), "text/plain")})
        assert upload.status_code == 200
        for _ in range(30):
            files = (await c.get(f"/api/knowledge/{base['id']}/files")).json()
            if files[0]["status"] != "indexing":
                break
            await asyncio.sleep(0.2)
        assert files[0]["status"] == "ready" and files[0]["chunks"] >= 1
        hits = (await c.get(f"/api/knowledge/{base['id']}/search", params={"q": "hotel reimbursed"})).json()
        assert hits and "150 euros" in hits[0]["text"]
    async with stack.client(user["token"]) as c:
        listing = (await c.get("/api/knowledge")).json()
        assert [b["name"] for b in listing["bases"]] == ["HR"] and not listing["bases"][0]["can_edit"]
        assert (await c.patch(f"/api/knowledge/{base['id']}", json={"name": "x"})).status_code == 403
        assert (await c.post("/api/knowledge", json={"name": "Mine", "visibility": "public"})).status_code == 403
        assert (await c.post("/api/knowledge", json={"name": "Mine"})).status_code == 200
        _, messages = await run_chat(c, "what does the travel policy say?")
        tool = [m for m in messages if m["role"] == "tool"][0]
        assert tool["name"] == "knowledge_search" and "150 euros" in tool["content"]
    async with stack.client(admin["token"]) as c:
        assert "Mine" not in [b["name"] for b in (await c.get("/api/knowledge")).json()["bases"]]


async def test_mcp_server_integration(stack, admin, user):
    async with stack.client(admin["token"]) as c:
        instance = (await c.post("/api/admin/connectors", json={
            "kind": "mcp", "name": "Helpdesk", "base_url": stack.mcp, "options": {"auth": "token"},
            "credential_mode": "shared", "shared_credentials": {"token": "tok123"}, "for_everyone": True})).json()
        result = (await c.post(f"/api/admin/connectors/{instance['id']}/test")).json()
        assert result["ok"] and "2 tools" in result["detail"]
    async with stack.client(user["token"]) as c:
        _, messages = await run_chat(c, "what's the weather?")
        tool = [m for m in messages if m["role"] == "tool"][0]
        assert tool["name"] == "helpdesk__get_weather" and tool["content"] == "Sunny in Berlin"
    last = [r for r in await stack.model_requests() if r["stream"]][-1]
    assert {"helpdesk__get_weather", "helpdesk__create_ticket"} <= set(last["tools"])


async def test_mcp_wrong_token(stack, admin):
    async with stack.client(admin["token"]) as c:
        instance = (await c.post("/api/admin/connectors", json={
            "kind": "mcp", "name": "Broken", "base_url": stack.mcp, "options": {"auth": "token"},
            "credential_mode": "shared", "shared_credentials": {"token": "nope"}, "for_everyone": False})).json()
        result = (await c.post(f"/api/admin/connectors/{instance['id']}/test")).json()
        assert not result["ok"] and "401" in result["detail"]
