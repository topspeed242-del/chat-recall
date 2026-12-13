"""keep_notes: short notes a model writes for itself and keeps for the whole chat.

The model sends its whole list each time. The newest list stays in the chat as the step's result; once that step
lies in the summarised part, notes_note() gives the text that goes into the model's instructions.
"""
from __future__ import annotations

from .errors import ToolError


def _tool(name: str, description: str, properties: dict, required: list[str]) -> dict:
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": required}}}


NOTES_TOOL = _tool(
    "keep_notes", "Keep short notes for yourself that stay in your memory for the whole chat, also after the app "
    "takes old results out or summarises older messages. In a long task, note what you will need later: what the "
    "user wants, decisions, and the names, paths, addresses and numbers you found, and what is left to do. Send "
    "the whole list every time; a note you leave out is dropped.",
    {"notes": {"type": "array", "items": {"type": "string"},
               "description": "All your notes, at most 10, one fact each, written so you understand them later"}},
    ["notes"])

NOTES_MAX, NOTE_CHARS, NOTES_CHARS = 10, 300, 1500


def clean_notes(raw) -> list[str]:
    """The notes as they are kept: at most NOTES_MAX, each one line of NOTE_CHARS, NOTES_CHARS in all."""
    if isinstance(raw, str):  # some models send one text with a note a line
        raw = raw.split("\n")
    notes: list[str] = []
    size = 0
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict):
            item = item.get("note") or item.get("text") or ""
        text = " ".join(str(item).split()).lstrip("-*• ")[:NOTE_CHARS]
        if not text or text in notes or size + len(text) > NOTES_CHARS:
            continue
        notes.append(text)
        size += len(text)
        if len(notes) >= NOTES_MAX:
            break
    return notes


def keep_notes(args: dict) -> dict:
    if not isinstance(args.get("notes"), (list, str)):
        raise ToolError("Give your notes as a list of short texts.", "No notes were given")
    notes = clean_notes(args["notes"])
    if not notes:
        return {"ok": True, "notes": [], "label": "Notes cleared",
                "content": "You keep no notes in this chat now."}
    return {"ok": True, "notes": notes, "label": f"Notes: {len(notes)} kept",
            "content": "These notes stay in your memory for the whole chat:\n" + "\n".join("- " + n for n in notes)
                       + "\nCall keep_notes again with the whole list when something changes."}


def notes_note(notes) -> str:
    """The model's notes for its instructions, once the step that wrote them is in the summarised part."""
    notes = clean_notes(notes)
    if not notes:
        return ""
    return ("\n\nYour notes in this chat (you wrote them with keep_notes; they are still true unless a later "
            "message says otherwise):\n" + "\n".join("- " + n for n in notes))
