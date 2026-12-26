import unittest

import numpy as np

import enhance
import pauses
import regional
import spoken_numbers
import studio
import vocabulary


class SpeechTests(unittest.TestCase):
    def test_region(self):
        weights = regional.weights()
        self.assertEqual(weights["coef"].shape, (1024, 7))
        self.assertEqual(
            regional.classify(weights["mean"], {"bn": 0.99}, weights), "bn"
        )

    def test_noise(self):
        self.assertTrue(pauses.quiet([np.zeros(5000)]))
        self.assertEqual(pauses.params().shape, (24,))
        self.assertEqual(enhance.gains(True).shape, (1024,))
        self.assertTrue(np.isfinite(enhance.enhance(np.zeros(32000), True)).all())

    def test_personal(self):
        self.assertEqual(
            vocabulary.changes("Send to Sama.", "Send to Sam."), [("Sama", "Sam")]
        )
        self.assertEqual(vocabulary.changes("Pay 30", "Pay 300"), [])
        self.assertEqual(vocabulary.changes("Example", ""), [])

    def test_mixed(self):
        self.assertEqual(vocabulary.mixed("मेरी मीटिंग है", "hi"), "मेरी meeting है")
        self.assertEqual(vocabulary.mixed("আজ মিটিং আছে", "bn"), "আজ meeting আছে")

    def test_restarts(self):
        self.assertEqual(vocabulary.fluent("I need I need a break."), "I need a break.")
        self.assertEqual(vocabulary.fluent("p-p-please wait"), "please wait")
        self.assertEqual(vocabulary.fluent("If the team"), "If the team")

    def test_packs(self):
        for pack, phrase, expected in [
            ("Medical", "m r i", "MRI"),
            ("Business", "g s t", "GST"),
            ("Software", "git hub", "GitHub"),
            ("General", "git hub", "git hub"),
        ]:
            self.assertEqual(studio.apply_pack(phrase, {"pack": pack}), expected)

    def test_number_bounds(self):
        self.assertEqual(spoken_numbers.params()["head.weight"].shape[0], 10)
        with self.assertRaises(ValueError):
            spoken_numbers.recognize(np.ones(90000))
