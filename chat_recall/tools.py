"""The two tools a model gets: recall (the chat's saved memory) and keep_notes (its own notes)."""
from __future__ import annotations

from . import memory, notes
from .errors import ToolError

TOOLS = [memory.RECALL_TOOL, notes.NOTES_TOOL]  # offer these with the app's own tools, after them


def run_tool(name: str, args, chat_id: str = "") -> dict | None:
    """Run `recall` or `keep_notes` for a model, as Ollama Chat does: {"ok", "content", "label"} and, for
    keep_notes, "notes" (keep it on the step's message). A refusal or failure comes back with "ok": False.
    None for any other tool name, so the app runs its own tools."""
    if name not in ("recall", "keep_notes"):
        return None
    try:
        if name == "keep_notes":
            return notes.keep_notes(args if isinstance(args, dict) else {})
        return memory.recall(args if isinstance(args, dict) else {}, chat_id)
    except ToolError as exc:
        return {"ok": False, "content": str(exc), "label": exc.label}
