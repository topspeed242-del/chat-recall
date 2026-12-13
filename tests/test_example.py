"""The README's integration example, run as it is written there.

The Python blocks of README.md that define request_messages and reply are executed, so the README cannot drift
from what works. Ollama's /api/chat is stood in for; the search model is the fake one of test_memory.
"""
import os
import re
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import offline  # noqa: E402,F401  no test reaches a real Ollama

import chat_recall  # noqa: E402
from chat_recall import memory as cm  # noqa: E402
from test_memory import INI, LOG, STORE, Base, bot, chapter_chat, long_chat, step  # noqa: E402

SYSTEM = "You are a helpful assistant."


def readme_code() -> dict:
    with open(os.path.join(os.path.dirname(HERE), "README.md"), encoding="utf-8") as f:
        blocks = re.findall(r"```python\n(.*?)```", f.read(), re.S)
    found = {}
    for wanted in ("def request_messages(", "def reply("):
        code = [b for b in blocks if wanted in b]
        if len(code) != 1:
            raise AssertionError(f"README.md must have one python block with {wanted!r}")
        exec(compile(code[0], "README.md", "exec"), found)  # noqa: S102  the README's own example
    return found


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.code = readme_code()

    def test_a_result_that_left_the_models_memory_says_which_step_it_was(self):
        sent = self.code["request_messages"](long_chat(), SYSTEM)
        self.assertEqual(sent[0], {"role": "system", "content": SYSTEM}, "no summary: the prompt as it is")
        self.assertEqual(sent[3]["content"], INI[:chat_recall.TRIM_KEEP] + chat_recall.trim_note(1))
        self.assertEqual(sent[4]["content"], LOG[:chat_recall.TRIM_KEEP] + chat_recall.trim_note(2))
        self.assertIn("recall(step=2) gives it back.", sent[4]["content"])
        self.assertTrue(sent[8]["content"].startswith("name,role"), "a whole result goes as it is")
        self.assertEqual(sent[2]["tool_calls"][0], {"function": {"name": "read_file", "arguments": {"path": "C:/app/server.ini"}}})
        self.assertEqual(self.code["request_messages"](long_chat(), SYSTEM), sent, "the same every time: the engine keeps its place")

    def test_steps_are_counted_on_from_the_summarised_part(self):
        chat = long_chat()
        chat["messages"][7]["trimmed"] = True
        chat["messages"][5:5] = [bot("", [("keep_notes", {"notes": ["server port 8443"]})]),
                                 step("keep_notes", "These notes stay", "Notes: 1 kept", notes=["server port 8443"])]
        chat["summary"] = {"text": "The server settings and its log were read.", "upto": 7}
        sent = self.code["request_messages"](chat, SYSTEM)
        self.assertEqual(sent[1]["content"], "Now look at the users file")
        self.assertTrue(sent[3]["content"].endswith(chat_recall.trim_note(4)), "three steps were before the summary")
        system = sent[0]["content"]
        self.assertTrue(system.startswith(SYSTEM))
        self.assertIn("- server port 8443", system)
        self.assertIn("\n1 read_file: Read server.ini\n2 run_command: Read the server log\n3 keep_notes: Notes: 1 kept", system)
        self.assertLess(system.index("The server settings and its log were read."), system.index("Your notes in this chat"))
        self.assertLess(system.index("Your notes in this chat"), system.index("Steps you took in that earlier part."))

    def test_what_was_recalled_goes_before_the_users_message(self):
        chat = long_chat()
        chat["messages"].append({"role": "user", "content": "Which port?",
                                 "recalled": {"text": chat_recall.AUTO_HEAD + "port = 8443", "count": 1}})
        last = self.code["request_messages"](chat, SYSTEM)[-1]
        self.assertEqual(last["content"], chat_recall.AUTO_HEAD + "port = 8443"
                         + "\n[End of what the app found. The user's message:]\nWhich port?")


class LoopTests(Base):
    def test_a_reply_recalls_by_itself_and_the_model_can_recall_more(self):
        self.save()
        code = readme_code()
        asked = []

        def ollama_chat(model, messages, tools):
            asked.append((messages, tools))
            if len(asked) == 1:
                return {"role": "assistant", "content": "",
                        "tool_calls": [{"function": {"name": "recall", "arguments": {"query": "port"}}}]}
            return {"role": "assistant", "content": "backup7, and the port is 8443."}

        code["ollama_chat"] = ollama_chat
        with mock.patch.object(cm, "start_index"):  # indexed in the test's own thread
            answer = code["reply"](STORE, self.id, "which volume had the disk quota error in the log?", "m", SYSTEM,
                                   [], lambda call: self.fail("only recall was called"))
        self.assertEqual(answer, "backup7, and the port is 8443.")
        first, tools = asked[0]
        self.assertEqual([t["function"]["name"] for t in tools], ["recall", "keep_notes"])
        self.assertTrue(first[-1]["content"].startswith(chat_recall.AUTO_HEAD))
        self.assertIn("ERROR disk quota exceeded on volume backup7", first[-1]["content"])
        second, _ = asked[1]
        self.assertEqual(second[-1]["role"], "tool")
        self.assertIn("port = 8443", second[-1]["content"])
        saved = STORE.get(self.id)["messages"]
        self.assertEqual([m["role"] for m in saved[-4:]], ["user", "assistant", "tool", "assistant"])
        self.assertIn("recalled", saved[-4])
        self.assertTrue(saved[-2]["label"].startswith("Recalled “port”"))

    def test_a_step_that_finds_nothing_says_where_the_chat_has_it(self):
        self.save()
        code = readme_code()
        asked = []

        def ollama_chat(model, messages, tools):
            asked.append(messages)
            if len(asked) == 1:
                return {"role": "assistant", "content": "",
                        "tool_calls": [{"function": {"name": "read_file", "arguments": {"path": "C:/app/server.ini"}}}]}
            return {"role": "assistant", "content": "Port 8443."}

        code["ollama_chat"] = ollama_chat
        gone = {"content": "That file was not found. Use find_files to get its exact name.", "label": "Not found"}
        with mock.patch.object(cm, "start_index"):
            code["reply"](STORE, self.id, "which port does the server use?", "m", SYSTEM, [], lambda call: dict(gone))
        result = asked[1][-1]
        self.assertEqual(result["role"], "tool")
        self.assertTrue(result["content"].startswith("That file was not found."))
        self.assertIn("recall(step=1) gives it back", result["content"])

    def test_the_model_reads_the_chapter_list_after_the_step_list(self):
        self.save(chapter_chat(), index=False)
        code = readme_code()
        asked = []

        def ollama_chat(model, messages, tools):
            asked.append(messages)
            return {"role": "assistant", "content": "The backup check is left."}

        code["ollama_chat"] = ollama_chat
        with mock.patch.object(cm, "start_index"):
            code["reply"](STORE, self.id, "Which tasks are left?", "m", SYSTEM, [], lambda call: self.fail("no tools"))
        system = asked[0][0]["content"]
        self.assertIn("Steps you took in that earlier part.", system)
        self.assertIn("Part 1, messages 1–4, step 1: Set up the office printer on the network", system)
        self.assertLess(system.index("Steps you took"), system.index("Parts of this chat that were summarised before"))


if __name__ == "__main__":
    unittest.main()
