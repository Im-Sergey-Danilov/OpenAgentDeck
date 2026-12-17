"""
Deterministic OpenAI-compatible model server for tests: picks tool calls from keywords in the user's message and
answers internal tasks (titles, notes, chat digests) with fixed JSON; records every request for inspection.
"""
import json
import re

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
REQUESTS: list[dict] = []
KEYWORD_TOOLS = (
    ("remember that", "remember", lambda text: {"note": "Prefers answers in German."}),
    ("report", "create_document", lambda text: {"title": "Q4 costs", "kind": "text", "content": {"markdown": "# Costs"}}),
    ("policy", "knowledge_search", lambda text: {"query": "hotel reimbursement"}),
    ("weather", "helpdesk__get_weather", lambda text: {"city": "Berlin"}),
)


@app.get("/v1/models")
def models():
    return {"data": [{"id": "test-model"}]}


@app.get("/requests")
def requests():
    return REQUESTS


def _internal(system: str, body: dict) -> str:
    if "maintain a short list of notes" in system:
        exchange = body["messages"][1]["content"]
        add = ["Works as head of logistics at ACME."] if "logistics" in exchange else []
        if "Remember this" in system:
            add = ["Likes short answers."]
        return json.dumps({"add": add, "remove": []})
    if "long-term memory of an assistant" in system:
        conversation = body["messages"][1]["content"]
        ids = re.findall(r"^- ([0-9a-f]{32}):", conversation, re.M)
        if "report" not in conversation.lower():
            return json.dumps({"digest": "The user said hello.", "files": {}})
        return json.dumps({"digest": "The user asked for a Q4 cost report; it was created.",
                           "files": {i: "Q4 cost report requested by the user." for i in ids}})
    return "Test chat"


def _chunk(delta: dict, finish: str | None = None) -> str:
    return "data: " + json.dumps({"choices": [{"delta": delta, "finish_reason": finish}]}) + "\n\n"


@app.post("/v1/chat/completions")
async def chat(request: Request):
    body = await request.json()
    system = body["messages"][0]["content"]
    REQUESTS.append({"system": system, "tools": [t["function"]["name"] for t in body.get("tools", [])],
                     "stream": bool(body.get("stream"))})
    if not body.get("stream"):
        return {"choices": [{"message": {"content": _internal(system, body)}}], "usage": {}}
    last = body["messages"][-1]
    offered = {t["function"]["name"] for t in body.get("tools", [])}

    def stream():
        if last["role"] == "tool":
            yield _chunk({"content": "done: " + str(last["content"])[:120]}, "stop")
        else:
            text = str(last["content"]).lower()
            call = next(((name, args(text)) for key, name, args in KEYWORD_TOOLS if key in text and name in offered), None)
            if call:
                yield _chunk({"tool_calls": [{"index": 0, "id": "call_1", "type": "function",
                                              "function": {"name": call[0], "arguments": json.dumps(call[1])}}]}, "tool_calls")
            else:
                yield _chunk({"content": "ok, got it"}, "stop")
        yield "data: " + json.dumps({"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 3}}) + "\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
