"""Regression cases for the private scoring environment, using invented test strings."""

import unittest

from validation.scoring import edits, filtered, money, old_words, units, view, words
from validation.tables import errors


class Scoring(unittest.TestCase):
    def test_spoken_parentheses(self):
        s = "Call (now please)!"
        self.assertEqual(old_words(s), ("call",))
        self.assertEqual(words(s), ("call", "now", "please"))
        self.assertEqual(words("..."), ())
        self.assertEqual(words("2 $"), ("2",))
        self.assertIn("$20", words("I have $20."))
        self.assertEqual(
            view("en", units("en", s), "call now please")["wer"], [3, 3, 0, 0, 0]
        )

    def test_currency(self):
        a, b = "7 $ e 8 $", "7 dollari e 8 dollari"
        x = view("it", units("it", a), b)
        self.assertEqual(errors(x["cer"]), 14)
        self.assertEqual(errors(x["money"]), 0)
        self.assertEqual(money(a), money(b))
        self.assertEqual(errors(view("it", units("it", b), a)["money"]), 0)

    def test_characters(self):
        x = view("sr", units("sr", "мама", "mama"), "mama", graph=True)
        self.assertEqual(errors(x["cer"]), 4)
        self.assertEqual(errors(x["field"]), 0)
        self.assertEqual(errors(x["latin"]), 0)
        self.assertEqual(
            view("hi", units("hi", "कि"), "", graph=True)["grapheme"], [1, 0, 0, 1, 0]
        )
        self.assertEqual(edits((), ("one", "two")), [0, 2, 2, 0, 0])

    def test_gate_reconstruction(self):
        r = {
            "segments": [[0, "one"], [1, "two"], [2, "three"], [3, "four"]],
            "confidence": [[0.6, -1], [None, None], [0.600001, -0.5], [0, -1.2]],
            "returned": "one two three four",
            "kept": "one",
            "id": "example",
        }
        filtered(r)
        with self.assertRaises(ValueError):
            filtered(dict(r, kept="one two"))
