"""
Minimal MCP server for tests (Streamable HTTP with session ids and event-stream answers), protected by a bearer token.
"""
import json, uuid
from fastapi import FastAPI, Request, Response
app = FastAPI()
TOOLS = [{"name": "get_weather", "description": "Weather for a city", "inputSchema": {"$schema": "x", "type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}, "annotations": {"readOnlyHint": True}},
         {"name": "create.ticket", "description": "Open a ticket", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}}}}]
SESSIONS = set()
@app.post("/mcp")
async def mcp(req: Request):
    if req.headers.get("authorization") != "Bearer tok123": return Response(status_code=401)
    m = await req.json()
    if "id" not in m: return Response(status_code=202)
    headers = {}
    if m["method"] == "initialize":
        sid = uuid.uuid4().hex; SESSIONS.add(sid); headers["Mcp-Session-Id"] = sid
        result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "Fake MCP"}}
    else:
        if req.headers.get("mcp-session-id") not in SESSIONS: return Response(status_code=404)
        if m["method"] == "tools/list": result = {"tools": TOOLS}
        elif m["method"] == "tools/call":
            a = m["params"]["arguments"]
            result = {"content": [{"type": "text", "text": f"Sunny in {a.get('city')}" if m["params"]["name"] == "get_weather" else f"Ticket '{a.get('title')}' #42 created"}]}
        else: return {"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "no method"}}
    body = "event: message\ndata: " + json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": result}) + "\n\n"
    return Response(body, media_type="text/event-stream", headers=headers)
