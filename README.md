# chat-recall

[![Tests](https://github.com/topspeed242-del/chat-recall/actions/workflows/tests.yml/badge.svg)](https://github.com/topspeed242-del/chat-recall/actions/workflows/tests.yml)

A memory behind the model's memory for long chats.

A local model has a fixed room (its context). In a long chat the app has to make room. It takes old step
results out of the model's memory, and later it turns the older part of the chat into a summary. The saved chat
still holds everything, but the model can no longer reach it. A summary loses details: a port in the middle of a
settings file, one error line in a long log.

chat-recall lets the model reach that part again. It is a small Python package: Python 3.10 or newer, standard
library only, MIT license. It comes from the Ollama Chat app (https://github.com/topspeed242-del/ollama-chat).

## What it does

A recall tool alone is not reliable. The model has to notice that it forgot something, and it often does not.
So the app does the remembering, and the tool is only one part of it.

1. **Passages of what the model no longer sees.** Every message and step result of a saved chat is cut into
   passages of 1,000 characters, with 120 characters shared with the next one. A passage of a step result
   carries what the step was asked (its purpose and command, path, query or address). A later piece of a long
   result also carries the result's own first lines, and a later piece of a long message its first line (at most
   150 characters). So a piece from the middle of a settings file is still found by the file's name. This is only
   for the search: the model is shown the piece as it is. The same text twice (a file read again, a listing run
   twice) is one passage, the newest copy. Only the hidden passages get numbers (embeddings)
   from the search model, bge-m3 in Ollama. This runs in the background, 8 passages at a time, and waits while
   a model is writing a reply. A chat that fits its model's room costs nothing. The numbers are kept in
   `<data_dir>/memory/<chat id>.vec` and `.json`. The text is never copied: it is read from the saved chat each
   time. The results of `recall`, `keep_notes` and `update_plan` are not made into passages.
2. **Hybrid search.** A search looks for the meaning (the numbers) and for the question's rare words together.
   A rare word weighs more (a name, a path, a number). Words that say nothing ("what", "with", "at", and their
   like in Arabic) do not count. How rare a word is, is counted on what each passage says itself, not on the
   lines in front of it. In a long chat almost every word of a question is somewhere, so only the words that the
   40 passages closest in meaning hold count against a passage. If the search model does not answer within 3
   seconds, or a passage has no numbers yet, the rare words alone decide.
3. **The app recalls by itself.** Before the model is asked, `auto(chat_id, text)` looks in the hidden part for
   what belongs to the user's new message. It returns at most 5 passages and 4,000 characters, and at most two
   pieces of one step's result. The app puts this text in front of the message. A message about something else
   brings nothing, and so does "thanks".
4. **A "continue" message looks for what the open tasks need.** "continue", "go ahead", "what's next?" or "كمل"
   holds nothing to look for. For such a message, `auto` asks with the chat's open items instead: the step of
   the model's plan that is in hand, the lines under "Still open" in the summary, the plan's steps still to do,
   and the model's newest notes. These are at most 8 questions, sent to the search model in one call. Up to 6
   passages come back, each question's best one first. The message itself is not looked for: in a long chat it
   only found the earlier "continue" messages. With nothing open, it brings nothing. A go-on message that asks
   something more ("go on, and check port 8443 too") is still a question.
5. **The map.** The model always sees an outline of what it no longer holds. A trimmed result keeps its first
   300 characters and a note that says which step it was: "[Step 14. The app took the rest of this result out
   of your memory to make room. It is saved: recall(step=14) gives it back.]" (`trim_note`). After a summary,
   `step_list` lists the summarised steps, one line each: "14 run_command: Read the end of the server log". It
   is made from the chat, not written by a model: the newest 120 steps and 4,000 characters at most. When a
   chat was summarised more than once, `chapter_list(chat_id)` lists its earlier parts after the step list, one
   line each: "Part 1, messages 1–4, step 1: Set up the office printer on the network" (the first message of
   that part). At most 20 lines and 2,400 characters. All three stay the same from request to request, so the
   engine does not read the chat again because of them.
6. **Two tools for the model.**
   - `recall(query)`: lines that hold the query as written, then lines that hold every word of it, each with
     the line before and after and its step. One plain word is matched as a whole word: "port" finds
     `port = 8443`, not every "report". Then the passages closest in meaning. At most 4,000 characters.
     `recall(step, part)`: one step's whole saved result, 4,000 characters a part.
   - `keep_notes(notes)`: the model's own short notes. At most 10 notes, 300 characters each, 1,500 in all. The
     model sends the whole list each time. Once the step that wrote them is in the summarised part, the app puts
     them into the model's instructions (`notes_note`).
7. **A step that finds nothing says where the chat has it.** A model that no longer sees a file it read earlier
   often reads it again. When the file has gone, models gave up and asked the user, though the memory held it.
   `seen_before(chat_id, args)` returns a line to add to such a step's result: "this chat looked at it before, in
   step 1 (Read server.ini) ... recall(step=1) gives it back". It looks at the step's `path`, `folder`, `files`,
   `file` or `name`, and names only steps the model no longer sees. Otherwise it returns "".
8. **Earlier summaries stay searchable.** A summary is made from the one before, and each one drops details. Keep
   a summary that a newer one replaces as a chapter (see the chat format). Each chapter is a hidden passage under
   its own head, "Earlier part 1 (messages 1–4, step 1), as summarised then", so `auto` and `recall` still find
   a decision that only an earlier summary holds. A line that later summaries repeat comes back once, from the
   part where it was first written.

## The chat format

chat-recall reads saved chats through a function you give it: `reader(chat_id)` returns the chat, or None.
A chat id is 8 to 32 lower-case letters and digits; any other id reads nothing.

A saved chat is a dict:

```json
{
  "messages": [
    {"role": "user", "content": "Read the server settings and the log"},
    {"role": "assistant", "content": "Reading both.", "tool_calls": [
      {"name": "read_file", "arguments": {"path": "C:/app/server.ini"}},
      {"name": "run_command", "arguments": {"command": "Get-Content C:/app/server.log", "purpose": "Read the server log"}}]},
    {"role": "tool", "tool_name": "read_file", "label": "Read server.ini", "content": "[server]\nhost = ...", "trimmed": true},
    {"role": "tool", "tool_name": "run_command", "label": "Read the server log", "content": "Exit code: 0\n..."}
  ],
  "summary": {"text": "## Goal\n...\n## Still open\n- ...", "upto": 2},
  "chapters": [{"text": "## Goal\n... (the summary before this one)", "from": 0, "upto": 1}]
}
```

The messages are Ollama-style:

- `role`: `user`, `assistant` or `tool`. `content`: the text.
- `tool_calls` on an assistant message: a list of `{"name", "arguments"}`. This is the `function` part of each
  of Ollama's tool calls; keep it flat like this, so each result knows what its step was asked.
- `tool_name` on a tool message: which tool ran. Every tool message is one step; steps are counted from 1 from
  the start of the chat. `label`: a short line that says what the step did. It is used in the passage heads and
  in the step list.
- `trimmed: true` on a tool message: the model no longer sees this result whole.
- `summary: {"text", "upto"}` on the chat: the messages before index `upto` are summarised; the model no longer
  sees them. Write the summary with headings ("Goal", "Done so far", "Still open", ...) so that `auto` can read
  the "Still open" part.
- `chapters` on the chat (optional): the summaries that newer ones replaced, oldest first. Each is
  `{"text", "from", "upto"}`: the messages from index `from` to before `upto`, the ones it was the first to
  cover. Each chapter starts where the one before ended, and none goes past the summary's `upto`. When you write
  a new summary, add the old one as a chapter from the last chapter's `upto` (or 0) to the old summary's `upto`.
  A chapter without text, or whose `from` is not before its `upto`, is left out.
- `notes` on a `keep_notes` tool message: the list `run_tool` returned. `plan` on a tool message: the model's
  plan at that step, a list of `{"step": "...", "status": "done" | "now" | "todo"}`.
- `recalled: {"text", "count"}` on a user message: what `auto` found for it (see below).
- `files` on a message (optional): attached documents, a list of `{"name", "text"}`. They are searched too.

chat-recall does not decide when to trim a result or when to summarise. Your app does that, and marks the chat.

## Quick start

```python
import chat_recall

chats = {}  # chat id -> saved chat; in an app this is the app's own store
chat_recall.configure(reader=chats.get, data_dir="data")

log = "\n".join(f"2026-12-01 10:{i // 60:02d}:{i % 60:02d} INFO request served" for i in range(80))
log += "\n2026-12-01 10:01:20 ERROR disk quota exceeded on volume backup7"
chats["chat0001"] = {"messages": [
    {"role": "user", "content": "Read the server log"},
    {"role": "assistant", "content": "", "tool_calls": [
        {"name": "run_command", "arguments": {"command": "Get-Content C:/app/server.log"}}]},
    {"role": "tool", "tool_name": "run_command", "label": "Read the server log", "content": log, "trimmed": True},
    {"role": "assistant", "content": "The log shows one error."},
    {"role": "user", "content": "Which volume had the disk quota error?"},
]}
chat_recall.start_index("chat0001")  # in the background; without Ollama the search uses words only

found = chat_recall.auto("chat0001", "Which volume had the disk quota error?")
print(found["text"])  # "[From the app: found earlier in this chat ...]" and the log's error line

print(chat_recall.run_tool("recall", {"query": "disk quota"}, "chat0001")["content"])
print(chat_recall.run_tool("recall", {"step": 1}, "chat0001")["label"])  # "Recalled step 1"
```

## Wire it into a chat loop

**1. Configure once.** `answering` tells the background work to wait while a model writes a reply: both share
the processor.

```text
chat_recall.configure(reader=store.get, answering=lambda: replying > 0, data_dir="data",
                      ollama_url="http://127.0.0.1:11434", embed_model="bge-m3")
```

**2. Index after each save, forget after a delete.** After a chat with a summary or a trimmed result is saved,
call `start_index(chat_id)`. It works out only what is new. When a chat is deleted, call `forget(chat_id)`.

```text
def put(chat_id, chat):
    ...  # save the chat
    if chat.get("summary") or any(m.get("trimmed") for m in chat["messages"]):
        chat_recall.start_index(chat_id)  # what the model no longer sees becomes searchable
```

**3. Before the request, recall by itself.** Save the chat with the user's new message first: the memory reads
the saved chat. Then call `auto(chat_id, text)`. If it found something, keep it on the message as
`recalled: {"text", "count"}`. Every later request sends the same text, so the engine keeps its place.

**4. Build the request.** The text `auto` found goes before the user message. A trimmed result goes as its first
300 characters and its `trim_note`. The summary, the model's notes, the step list and the chapter list go into
the system prompt.

```python
import chat_recall


def summary_note(text: str) -> str:
    return ("\n\nEarlier in this chat (the app summarised the older messages; you no longer see them):\n" + text
            + "\nIf the user refers to something that is in neither this summary nor the messages, say you no "
              "longer have it instead of guessing.")


def request_messages(chat: dict, system_prompt: str, chat_id: str = "") -> list[dict]:
    """The messages for Ollama's /api/chat, made from a saved chat."""
    summary = chat.get("summary") or {}
    upto = summary.get("upto", 0) if summary.get("text") else 0
    earlier, recent = chat["messages"][:upto], chat["messages"][upto:]
    step = sum(1 for m in earlier if m["role"] == "tool")  # steps count from the start of the chat
    out = []
    for m in recent:
        if m["role"] == "user":
            content = m["content"]
            recalled = m.get("recalled")
            if recalled and recalled.get("text"):
                content = recalled["text"] + "\n[End of what the app found. The user's message:]\n" + content
            out.append({"role": "user", "content": content})
        elif m["role"] == "assistant":
            wire = {"role": "assistant", "content": m["content"]}
            if m.get("tool_calls"):
                wire["tool_calls"] = [{"function": call} for call in m["tool_calls"]]
            out.append(wire)
        elif m["role"] == "tool":
            step += 1
            content = m["content"]
            if m.get("trimmed") is True and len(content) > chat_recall.TRIM_KEEP + len(chat_recall.TRIM_NOTE):
                content = content[:chat_recall.TRIM_KEEP] + chat_recall.trim_note(step)
            out.append({"role": "tool", "tool_name": m["tool_name"], "content": content})
    prompt = system_prompt
    if upto:
        # the model's newest notes written before the summary's end; later ones it still reads in the chat
        notes = next((m["notes"] for m in reversed(earlier) if m["role"] == "tool"
                      and m.get("tool_name") == "keep_notes" and isinstance(m.get("notes"), list)), [])
        prompt += (summary_note(summary["text"]) + chat_recall.notes_note(notes) + chat_recall.step_list(earlier)
                   + chat_recall.chapter_list(chat_id))
    return [{"role": "system", "content": prompt}] + out
```

**5. Offer the tools and run them.** Offer `chat_recall.TOOLS` (`RECALL_TOOL` and `NOTES_TOOL`) after your own
tools. `run_tool(name, args, chat_id)` runs `recall` and `keep_notes` and returns None for any other name. Keep
the result's `label` on the step's message, and for `keep_notes` its `notes`.

```python
import json
import re
import urllib.request

import chat_recall

OLLAMA = "http://127.0.0.1:11434"


def found_nothing(result: dict) -> bool:
    """Your own tools' words for "nothing there". These are Ollama Chat's."""
    return bool(re.search(r"^(?:That file was not found|No file name contains|No line contains)|\b0 items\s+\(empty\)",
                          result.get("content") or ""))


def ollama_chat(model: str, messages: list, tools: list) -> dict:
    body = json.dumps({"model": model, "messages": messages, "tools": tools, "stream": False}).encode("utf-8")
    req = urllib.request.Request(OLLAMA + "/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as res:
        return json.loads(res.read().decode("utf-8"))["message"]


def reply(store, chat_id, text, model, system_prompt, my_tools, run_my_tool) -> str:
    chat = store.get(chat_id)
    chat["messages"].append({"role": "user", "content": text})
    store.put(chat_id, chat)                       # the memory reads the saved chat
    found = chat_recall.auto(chat_id, text)        # empty when nothing is hidden or nothing fits
    if found["text"]:
        chat["messages"][-1]["recalled"] = {"text": found["text"], "count": found["count"]}
    for _ in range(20):                            # at most 20 rounds of tool steps
        message = ollama_chat(model, request_messages(chat, system_prompt, chat_id), my_tools + chat_recall.TOOLS)
        calls = [c["function"] for c in message.get("tool_calls") or []]
        chat["messages"].append({"role": "assistant", "content": message.get("content") or "", "tool_calls": calls})
        if not calls:
            break
        for call in calls:
            result = chat_recall.run_tool(call["name"], call.get("arguments") or {}, chat_id) or run_my_tool(call)
            if found_nothing(result):              # your own test: not found, no match, empty folder
                result["content"] += chat_recall.seen_before(chat_id, call.get("arguments"))
            done = {"role": "tool", "tool_name": call["name"], "content": result["content"], "label": result["label"]}
            if "notes" in result:
                done["notes"] = result["notes"]    # the model's notes from this step on
            chat["messages"].append(done)
        store.put(chat_id, chat)                   # recall reads the saved chat
    store.put(chat_id, chat)
    return chat["messages"][-1]["content"]
```

In Ollama Chat, a cloud model gets neither tool, no step list, no notes and nothing recalled: what the chat's
steps found on the user's computer is not sent out a second time. Do the same if that matters to you.

## Measured results

Measured on 13 December 2026 on one PC, with the app idle and bge-m3 on the processor.

The test chat had 45 messages and 20 steps, with facts planted where a real chat has them: a host and port in the
middle of a settings file, one ERROR line among 76 log lines, a phone's serial number in a command's output, a
version on a web page, sales totals from a CSV file, a decision and a message in Arabic. The assistant's own
replies said little, and the files were no longer on disk, so the chat was the only place the facts were. Its
older part (36 messages) was summarised by the app's own summariser, and two later results were trimmed. The
summary kept 5 of the 9 planted facts. It lost the host and port, the log's error line, the firewall's
addresses and the disk space.

Each model got 12 questions, each in a fresh copy of the chat, three ways: with the whole chat still in its
memory ("nothing forgotten"), as the app was before chat-recall, and with chat-recall. Right answers out of 12,
and the seconds for all 12:

| Model | Nothing forgotten | Before chat-recall | With chat-recall |
|---|---|---|---|
| Coder (Qwen4 35B) | 11, 113 s | 8, 172 s | 12, 152 s |
| Everyday (Gemma 4 12B) | 12, 62 s | 8, 148 s | 12, 90 s |
| Big thinker (bonsai-2 27B) | 12, 262 s | 7, 323 s | 12, 169 s |

- Before chat-recall, every model missed the port, the log error, the firewall's addresses and "continue". For
  "continue", one model asked the user for a fact it had read itself.
- With chat-recall, most answers took one request and no tool step: the app had already brought back the part
  that answers. "Continue with what is left to do." brought back the settings file, the log's error line and the
  sales, and all three models wrote the handover note with every fact in it.
- The one wrong answer with nothing forgotten (Qwen4, a password) was a mistake of the test's checker: "there was
  no password in that file" is right.
- A request held about 26,000 tokens with nothing forgotten, about 8,400 before, and about 8,800 to 10,300 with
  chat-recall (what was brought back plus the step list).
- Asking the memory took 0.02 to 0.06 s for a message and 0.17 s for "continue" (five questions at once). The 61
  hidden passages of the test chat got their numbers in 8.7 s.

### How a passage is judged to fit a message

The rule (`fits` and `askable`) was measured on a real chat of 187 messages (409 passages, 320 of them hidden)
with 18 questions. By meaning alone, passages that answer the question scored 0.55 to 0.78. Passages for
questions the chat cannot answer (the weather, a poem) scored up to 0.49. "continue" and "yes do it" scored 0.45
to 0.79 on short lines such as "yes". So:

- A message needs something to look for: four words, or a name (a file, an address, a number).
- A passage fits by meaning alone from 0.62; from 0.55 when it also holds a good part of the question's rare
  words; from 0.45 when it holds most of them; and by rare words alone when the search model is not there.
- Only words that the hidden part itself uses count as the question's words, and words that say nothing do not
  count.
- A short reply ("Let me read the manifest first.") is not brought back, unless it names something
  ("connected at 127.0.0.1:7555"). The user's own short message is, when it holds the question's rare words
  ("Keep 14 days of backups, not 30." for "How many days of backups did I ask you to keep?").

With these rules, 9 of the 11 questions the real chat can answer brought back the right passage, and none of the
7 it cannot answer brought back anything. The two misses (a question in Arabic about an English chat, and a
vague question about a library) are left to the step list and the recall tool.

### Round 2: harder questions

Sixteen more questions on the same test chat, asked the way people ask: other words than the chat's ("Is
encryption switched on?" for `tls = on`), Arabic about English facts, a typo, a vague one ("What was that problem
in the log again?"), one that needs two places, a single name ("How big is archive13?"), one word ("port?"),
"ok, what's next?", and two that only look like the chat ("What port does SSH use by default?", "Who wrote the
novel Dune?"). By itself chat-recall brought the answer for 11 of 21 questions (round 1's included). Questions in
Arabic about English facts scored 0.45 to 0.54 by meaning, unrelated questions on the same subject up to 0.555,
so the bar for them was not lowered. Three changes:

- **A name of the question is enough.** A word of letters and digits ("archive13") or a number of four digits or
  more ("8443"), held by at most 3 passages (`NAME_PASSAGES`), makes a passage that holds it fit. A year is no
  name.
- **A reply that fits brings the results it speaks of.** "The log shows one backup error during the night" fitted
  the vague question; the log's passage with the error line did not. A message or reply that fits now brings the
  best two passages (`FOLLOW_PASSAGES`) of the steps right around it: the results just before it and the steps it
  asked for. Not for "continue", and not its whole turn (one real turn had 98 steps).
- **A step that finds nothing says where the chat has it** (`seen_before`, above).

After them chat-recall brought the answer by itself for 16 of 21, and the unrelated questions still brought
nothing. Live, 16 questions each: Gemma 14, Qwen4 15, bonsai 15 (Gemma before chat-recall: 3). The misses were
models that read a gone file again and asked the user; with `seen_before` those questions were 9 of 9 on all
three models, each going from the note straight to recall.

### 0.3.0: super long chats

Version 0.3.0 carries Ollama Chat's spec 040 (its version 40; 0.2.0 is its version 39). Measured on 13 December
2026 on the same PC:

| Check | 0.2.0 | 0.3.0 |
|---|---|---|
| The test chat at the end of a long real chat (890 passages), facts found by `auto` alone, of 24 | 14 | 18 |
| The test chat alone, of 24 | 18 | 19 |
| Slowest question in the long chat | 0.7 s | 0.5 s |
| A chat summarised three times, found by `auto` alone, of 6 | | 5 |
| [Chat Memory Bench](https://github.com/topspeed242-del/chat-memory-bench) 1.0, facts found of 24 (chats of 48, 650 and 3,048 messages) | 18, 17, 18 | 19, 19, 19 |

- Questions the chats cannot answer brought back no more than with 0.2.0.
- Live, with Qwen4, Gemma and bonsai: the chat summarised three times 6 of 6 each, the 12 questions of the first
  table 12 of 12 each, and the 16 of round 2 16 of 16 each, with nothing made up.
- "continue" in a real long chat brought back 5 old messages and replies with 0.2.0. With 0.3.0 it brings only
  what the summary's open items need.
- The passages' keys changed, so a chat indexed by 0.2.0 gets its numbers again, in the background; meanwhile the
  rare words decide. The long chat took 153 s for 890 passages.

## Requirements

- Python 3.10 or newer. No other packages.
- For search by meaning: Ollama with the bge-m3 model (`ollama pull bge-m3`). It runs on the processor
  (`num_gpu: 0`), so the chat model keeps the graphics card.
- Without Ollama or bge-m3 it still works, on words only: `recall` finds lines and passages by their words, and
  `auto` brings back passages that hold the question's rare words.

## Tests

From the repository folder:

```text
python -m unittest discover -s tests
```

The tests use a stand-in for the search model and need no network. Any connection to Ollama's port (11434) fails
in the tests, so a test can never reach a real Ollama.

## License

MIT. See [LICENSE](LICENSE).
