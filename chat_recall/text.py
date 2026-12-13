"""Text helpers, as in Ollama Chat's document search: a text cut into passages, the words of a text for exact
matching, and meaning as numbers (embeddings) from a search model in Ollama (bge-m3, on the processor).
"""
from __future__ import annotations

import array
import json
import math
import re
import urllib.error
import urllib.request

from .errors import ToolError

OLLAMA = "http://127.0.0.1:11434"  # set by configure()
EMBED_MODEL = "bge-m3"             # set by configure()
CHUNK_CHARS = 1000
OVERLAP = 120

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def split_text(text: str, size: int = CHUNK_CHARS, overlap: int = OVERLAP) -> list[str]:
    """Pieces of about `size` characters, cut at line ends; each piece starts with the end of the one before."""
    units = []
    for line in text.split("\n"):
        line = line.rstrip()
        while len(line) > size:
            cut = line.rfind(" ", int(size * 0.6), size)
            cut = cut if cut > 0 else size
            units.append(line[:cut])
            line = line[cut:].lstrip()
        units.append(line)
    pieces, current, length = [], [], 0
    for unit in units:
        if current and length + len(unit) + 1 > size:
            piece = "\n".join(current).strip()
            if piece:
                pieces.append(piece)
            tail, tail_len = [], 0
            for earlier in reversed(current):
                if tail_len + len(earlier) + 1 > overlap:
                    break
                tail.insert(0, earlier)
                tail_len += len(earlier) + 1
            current, length = tail, tail_len
        current.append(unit)
        length += len(unit) + 1
    piece = "\n".join(current).strip()
    if piece:
        pieces.append(piece)
    return pieces


def embed(texts: list[str]) -> list[array.array]:
    """One list of numbers per text, from the search model in Ollama. Runs on the processor on purpose."""
    body = json.dumps({"model": EMBED_MODEL, "input": texts, "truncate": True, "keep_alive": "20m",
                       "options": {"num_gpu": 0}}).encode("utf-8")
    req = urllib.request.Request(OLLAMA + "/api/embed", data=body, headers={"Content-Type": "application/json"})
    try:
        with OPENER.open(req, timeout=600) as res:
            vectors = json.loads(res.read().decode("utf-8"))["embeddings"]
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ToolError(f"The search model ({EMBED_MODEL}) is not installed in Ollama.",
                            "The search model is not installed") from None
        raise ToolError(f"Ollama could not prepare the search (error {exc.code}).", "Document search did not work") from None
    except (OSError, ValueError, KeyError):
        raise ToolError("Ollama is not running, so the documents cannot be searched right now.",
                        "Document search did not work") from None
    out = []
    for v in vectors:
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        out.append(array.array("f", (x / norm for x in v)))
    return out


_ARABIC = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي", "ـ": ""})
_MARKS = re.compile(r"[ً-ْٰ]")
_WORD = re.compile(r"[^\W_]+")


def words(text: str) -> set[str]:
    """The words of a text for exact matching: lower case, Arabic spelling variants folded together."""
    text = _MARKS.sub("", text.lower()).translate(_ARABIC)
    return {w for w in _WORD.findall(text) if len(w) > 1}
