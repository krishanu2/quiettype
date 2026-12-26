"""Regression checks for the trained local models."""

import unittest

import numpy as np

from enhance import enhance
from lingual import CODES, NAMES, confident, drift


class TrainedModelTests(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual(len(CODES), 97)
        self.assertEqual(len(NAMES), 100)

    def test_short(self):
        self.assertIsNone(confident("OK"))

    def test_examples(self):
        for code, line in [
            (
                "en",
                "Please send the final project report to the entire team tomorrow morning.",
            ),
            ("hi", "कृपया आज शाम तक सभी ज़रूरी दस्तावेज़ मुझे भेज दीजिए।"),
            ("bn", "আমরা আগামীকাল সকালে সবাই মিলে নতুন প্রকল্প নিয়ে আলোচনা করব।"),
            ("es", "Por favor, envíame el informe del proyecto mañana por la mañana."),
            ("ar", "يرجى إرسال تقرير المشروع إلى الفريق غدا في الصباح."),
            ("ja", "明日の朝までに会議の資料を全員に送ってください。"),
        ]:
            with self.subTest(code=code):
                self.assertEqual(confident(line), code)

    def test_guard(self):
        en = "Please send the project report tomorrow morning."
        self.assertTrue(
            drift(
                en, "Por favor, envíame el informe del proyecto mañana por la mañana."
            )
        )
        self.assertFalse(drift(en, en))

    def test_audio_lengths(self):
        for n in [0, 300, 8000, 16000, 23451]:
            data = np.zeros(n, dtype="float32")
            self.assertTrue(np.array_equal(data, enhance(data)))
        x = np.random.default_rng(42).normal(size=16101).astype("float32")
        y = enhance(x)
        self.assertEqual(len(y), len(x))
        self.assertTrue(np.isfinite(y).all())
