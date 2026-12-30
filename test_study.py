import unittest
from engine import *
from analysis import wilson, delivery, errors
from speech import pt_score


class Study(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(score("", "")["ins"], 0)
        self.assertEqual(score("", "thank you")["ins"], 2)
        self.assertEqual(score("good morning", "")["delete"], 2)

    def test_direction(self):
        s = score("red bird blue sky", "a red bird green sky")
        self.assertEqual((s["ins"], s["delete"], s["sub"]), (1, 0, 1))

    def test_language(self):
        self.assertEqual(errors(pt_score("Olá, João!", "olá joão")), 0)
        self.assertEqual(errors(pt_score("avô", "avó")), 1)

    def test_rate(self):
        self.assertEqual(wilson(0, 100), (0, 3.7))

    @unittest.skipUnless(
        (W / "jobs.wav").exists(), "run make setup for audio integration"
    )
    def test_chunk(self):
        off, x = list(chunks(load(W / "jobs.wav")))[38]
        self.assertEqual((off, len(x)), (5319360, 82880))
        np.testing.assert_array_equal(pause(), x)
        self.assertEqual(delivery("")["delivery_n"], 2309)
