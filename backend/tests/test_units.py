"""
Unit tests for pure helpers: chunking, name sanitising, note matching, MCP schema handling and activity labels.
"""
from app.services.agent.activity_labels import activity_label
from app.services.connectors.custom_api import CustomApiConnector
from app.services.connectors.mcp import McpConnector
from app.services.knowledge.chunker import Chunker
from app.services.notes.note_service import _norm


def test_chunker_respects_size_and_keeps_all_text():
    text = "\n\n".join(f"Paragraph {i}. " + "word " * 60 for i in range(20))
    chunks = Chunker(size=500, overlap=50).split(text)
    assert len(chunks) > 5
    assert all(len(c) <= 600 for c in chunks)
    assert all(f"Paragraph {i}." in "".join(chunks) for i in range(20))


def test_chunker_splits_one_huge_paragraph():
    chunks = Chunker(size=300, overlap=0).split("x" * 1000)
    assert len(chunks) >= 3


def test_safe_name_strips_brackets_and_dedupes():
    taken: set[str] = set()
    assert CustomApiConnector.safe_name("projects[]", taken) == "projects"
    assert CustomApiConnector.safe_name("projects", taken) == "projects_2"
    assert " " not in CustomApiConnector.safe_name("a b/c", taken)


def test_note_matching_ignores_case_and_punctuation():
    assert _norm("Prefers answers in German.") == _norm("prefers answers in german")


def test_mcp_schema_and_approval_rules():
    connector = McpConnector("Helpdesk", "http://x/mcp", {"approval": "writes", "allowed_tools": "a, b"}, {"token": "t"})
    schema = connector._schema({"inputSchema": {"$schema": "x", "properties": {"q": {"type": "string"}}}})
    assert schema == {"properties": {"q": {"type": "string"}}, "type": "object"}
    assert connector._needs_approval({"annotations": {"readOnlyHint": True}}) is False
    assert connector._needs_approval({}) is True
    assert connector._allowed("a") and not connector._allowed("c")
    assert connector._headers() == {"Authorization": "Bearer t"}
    assert McpConnector.fields_for({"auth": "none"}) == []


def test_activity_labels():
    assert "Berlin" in activity_label("web_search", {"query": "Berlin weather"})
    assert activity_label("remember", {}) == "Saving a note"
    assert activity_label("kimai__list_projects", {}, "Kimai").startswith("Using Kimai")
