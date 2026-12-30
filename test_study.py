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


class Languages(unittest.TestCase):
    def test_coverage(self):
        from languages import packs, panels, plan, primary, panel
        from analysis import order

        self.assertEqual(len(packs), 94)
        self.assertEqual(sorted(panel(x) for x in packs if primary(x)), sorted(panels))
        self.assertEqual(sum(len(plan(n)) for n in order) * 12, 4152)

    def test_marks_and_spacing(self):
        from languages import chars

        self.assertEqual(chars("Café!"), chars("cafe\u0301"))
        self.assertNotEqual(chars("क"), chars("कि"))
        self.assertEqual(chars("空 白"), chars("空白。"))


class Gating(unittest.TestCase):
    def test_generated_timestamps_can_overrun_their_chunk(self):
        from analysis import gate_replay

        text, burst = gate_replay(
            [
                (329, "before"),
                (332.46, "repeat"),
                (345, "repeat"),
                (337.64, "My second story"),
                (342.82, "after"),
            ]
        )
        self.assertEqual(text, "before My second story after")
        self.assertEqual(burst, "repeat repeat")
