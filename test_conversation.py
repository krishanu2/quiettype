import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import conversation
import studio
import vocabulary
from paired_eval import read_outputs, summarize


class ConversationTests(unittest.TestCase):
    def test_repeated_starts(self):
        for text, goal in [
            ("p-p-please call", "please call"),
            ("I was I was going", "I was going"),
            ("मैं मैं आज", "मैं आज"),
            ("আমি আমি বলছি", "আমি বলছি"),
        ]:
            self.assertEqual(conversation.smooth(text), goal)

    def test_preservation(self):
        for text in [
            "I don't I don't know",
            "no, no",
            "very very good",
            "I need 5 I need 5",
            "I was. I was ready.",
            "I had had enough.",
            "He said I mean it.",
        ]:
            self.assertEqual(conversation.polish(text), text)

    def test_mix(self):
        self.assertEqual(vocabulary.mixed("क्लिक करें", "hi"), "click करें")
        self.assertEqual(vocabulary.mixed("ফাইলটা", "bn"), "file-টা")
        self.assertEqual(vocabulary.mixed("ফাইলের", "bn"), "file-এর")

    def test_original(self):
        self.assertEqual(
            studio.format_text("Um, I I need", {"raw": True}, "Standard"),
            "Um, I I need",
        )

    def test_offline_pairing(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = d / "sample.wav"
            digest = hashlib.sha256(b"test").hexdigest()
            cases = [(path, digest, "hello world")]
            self.assertIsNone(read_outputs(d, cases, "wispr"))
            meta = d / "sample.wispr.json"
            meta.write_text(json.dumps(dict(text="hello", sha256="different")))
            with self.assertRaises(ValueError):
                read_outputs(d, cases, "wispr")
            meta.write_text(json.dumps(dict(text="hello", sha256=digest)))
            result = summarize(cases, read_outputs(d, cases, "wispr"))
            self.assertEqual(result["overall"]["edits"], 1)
