import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import studio
from meeting import Meeting


class TestStudio(unittest.TestCase):
    def test_score(self):
        from benchmark import errors, words

        self.assertEqual(errors(words("Hello, Nina."), words("hello nina")), 0)
        self.assertEqual(errors(words("one two three"), words("two four")), 2)

    def test_number_equivalence(self):
        self.assertFalse(studio.changed_details("five on Friday", "5 on Friday"))
        self.assertTrue(studio.changed_details("five on Friday", "6 on Friday"))

    def test_detail_warning(self):
        diff = studio.changed_details(
            "Sam will not pay 300 on Friday", "Sam pays 400 on Monday"
        )
        self.assertEqual(set(diff), {"300", "400", "friday", "monday", "not"})
        self.assertEqual(
            studio.changed_details("QuietType", "quiet type", "quiet type = QuietType"),
            ["quiettype"],
        )

    def test_routing(self):
        with patch.object(studio, "available", return_value=list(studio.WRITERS)):
            self.assertEqual(studio.choose({}, "Grammar"), "Qwen 1.5B")
            self.assertEqual(studio.choose({}, "Summary"), "Llama 3.2 1B")
            self.assertEqual(
                studio.choose({"writer": "Qwen 0.5B"}, "Summary"), "Qwen 0.5B"
            )
        with patch.object(studio, "available", return_value=["Qwen 0.5B"]):
            self.assertEqual(studio.choose({}, "Grammar"), "Qwen 0.5B")

    def test_history(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(studio, "HOME", Path(directory)),
        ):
            data = studio.read()
            data["history"].append(["today", "Email", "confidential example"])
            studio.save(data)
            self.assertNotIn(
                b"confidential", (studio.HOME / "profile.dat").read_bytes()
            )
            self.assertEqual(data, studio.read())

    def test_commands(self):
        self.assertEqual(studio.command("Make it shorter!"), "Shorten")
        self.assertIsNone(studio.command("Please send this to Sam."))

    def test_context(self):
        with patch("win32gui.GetWindowText", return_value="Inbox - Gmail"):
            self.assertEqual(studio.context(123), "Email")

    def test_personalize(self):
        p = dict(
            dictionary="quiet type = QuietType", snippets=r"my sign off = Best,\nSam"
        )
        self.assertEqual(
            studio.format_text("My sign off.", p, "Standard"), "Best,\nSam"
        )
        self.assertEqual(studio.format_text("Quiet type.", p, "Chat"), "QuietType")
        self.assertEqual(
            studio.format_text("Hello Jo, we use quiet type.", p, "Email"),
            "Hello Jo,\n\nwe use QuietType.",
        )
        self.assertEqual(studio.format_text("um = 1", p, "Code"), "um = 1")
        with self.assertRaises(ValueError):
            studio.pairs("missing separator")

    def test_correction(self):
        self.assertEqual(
            studio.clean_text("Meet at five, actually no, make it six."), "Meet at six."
        )
        self.assertEqual(
            studio.clean_text("Um, hello new paragraph World."), "hello\n\nWorld."
        )

    def test_action_quotes(self):
        result = studio.actions("We meet Friday. Sam will prepare the report.")
        self.assertIn("Sam will prepare the report.", result)
        self.assertNotIn("Friday", result)

    def test_two_sources(self):
        events = []
        done = threading.Event()

        def post(evt):
            events.append(evt)
            if evt[0] == "finished":
                done.set()

        class Dummy:
            def __init__(self, **kwargs):
                self.receive = kwargs.get("callback") or kwargs.get("stream_callback")

            def start(self):
                self.receive(np.ones((16000, 1), dtype="float32"), 16000, None, 0)

            def close(self):
                pass

            def terminate(self):
                pass

            def get_default_wasapi_loopback(self):
                return dict(index=1, defaultSampleRate=48000, maxInputChannels=2)

            def open(self, **kwargs):
                stream = Dummy(**kwargs)
                stream.receive(
                    np.ones((48000, 2), dtype="float32").tobytes(), 48000, None, 0
                )
                return stream

        class Sound:
            InputStream = Dummy

        m = Meeting(lambda a, *args: str(len(a)), None, post, True)
        with patch("pyaudiowpatch.PyAudio", Dummy):
            m.start(Sound)
            m.stop.set()
            self.assertTrue(done.wait(5))
        self.assertIn("Speakers   16000", events[0][1])
        self.assertIn("Mic   16000", events[1][1])


if __name__ == "__main__":
    unittest.main()
