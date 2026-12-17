"""
Human-readable progress labels for tool calls, shown to users while the agent works.
"""
from urllib.parse import urlparse

FIXED = {
    "run_command": "Running a command in the sandbox",
    "share_workspace_file": "Sharing a file from the workspace",
    "list_chat_files": "Looking at the chat's files",
    "memory_overview": "Checking what is in memory",
    "start_task": "Preparing the task brief",
    "update_plan": "Updating the plan",
    "remember": "Saving a note",
    "forget": "Removing a note",
}


def _short(value, limit: int = 60) -> str:
    text = str(value or "").replace("\n", " ").strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def activity_label(name: str, args: dict, source: str = "") -> str:
    if name in FIXED:
        return FIXED[name]
    if name == "web_search":
        return f"Searching the web for “{_short(args.get('query'))}”"
    if name == "fetch_url":
        return f"Reading {urlparse(str(args.get('url', ''))).hostname or 'a web page'}"
    if name == "create_document":
        return f"Writing document “{_short(args.get('title'), 40)}”"
    if name == "update_document":
        return "Editing the document"
    if name in ("read_document", "read_file"):
        return "Reading the document"
    if name == "open_file_as_document":
        return "Opening the file in the editor"
    if name == "knowledge_search":
        return f"Searching the knowledge base for “{_short(args.get('query'))}”"
    if name == "memory_search":
        about = args.get("query") or args.get("sender") or ""
        return f"Searching memory{f' for “{_short(about)}”' if about else ''}"
    if "__" in name:
        operation = name.split("__", 1)[1].replace("_", " ")
        return f"Using {source or name.split('__')[0]}: {operation}"
    return f"Using {name.replace('_', ' ')}"
