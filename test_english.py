import unittest
from collections import deque
from unittest.mock import patch

import numpy as np

import quiettype
from meeting import Meeting


class EnglishDictation(unittest.TestCase):
    def test_model_routing(self):
        for language, size, expected in [
            ("English", "base", "base.en"),
            ("Auto detect", "base", "base"),
            ("Hindi", "base", "base"),
            ("English", "small", "small"),
        ]:
            with (
                self.subTest(language=language, size=size),
                patch.object(
                    quiettype, "profile", dict(language=language, speech=size)
                ),
            ):
                self.assertEqual(quiettype.speech_model(), expected)

    def test_pause_processes_once_and_keeps_tail(self):
        audio = []
        events = []

        def decode(data, lang, clean):
            audio.append(len(data))
            return "phrase"

        session = Meeting(decode, "en", events.append, False)
        session.live = True
        blocks = deque([np.ones(12000)])
        session.buffers["Mic"] = (blocks, 16000)
        ticks = iter([False, False, True])

        def wait(timeout):
            final = next(ticks)
            blocks.append(np.ones(1600) if final else np.zeros(4000))
            return final

        with patch.object(session.stop, "wait", wait):
            session.collect()
        session.consume()
        self.assertEqual(audio, [20000, 1600])
        self.assertEqual([e[0] for e in events], ["segment", "segment", "finished"])
