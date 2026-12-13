"""chat-recall: a memory behind the model's memory for long chats.

Call configure() first. See README.md for the chat format and how to wire it into a chat loop.
"""
from .errors import ToolError
from .memory import (
    AUTO_CHARS, AUTO_HEAD, RECALL_TOOL, TRIM_KEEP, TRIM_NOTE, TRIM_RECALL, askable, auto, chapter_list, configure,
    fits, forget, going_on, index, memory_dir, open_items, passages, recall, search, seen_before, start_index,
    step_list, trim_note,
)
from .notes import NOTE_CHARS, NOTES_CHARS, NOTES_MAX, NOTES_TOOL, clean_notes, keep_notes, notes_note
from .text import embed, split_text, words
from .tools import TOOLS, run_tool

__version__ = "0.3.0"

__all__ = [
    "AUTO_CHARS", "AUTO_HEAD", "NOTE_CHARS", "NOTES_CHARS", "NOTES_MAX", "NOTES_TOOL", "RECALL_TOOL", "TOOLS",
    "TRIM_KEEP", "TRIM_NOTE", "TRIM_RECALL", "ToolError", "askable", "auto", "chapter_list", "clean_notes",
    "configure", "embed", "fits", "forget", "going_on", "index", "keep_notes", "memory_dir", "notes_note",
    "open_items", "passages", "recall", "run_tool", "search", "seen_before", "split_text", "start_index",
    "step_list", "trim_note", "words",
]
