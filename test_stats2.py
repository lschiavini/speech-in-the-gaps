import unittest
from itertools import product
from stats2 import paired, exact, holm


class Inference(unittest.TestCase):
    def test_exact_matches_enumeration(self):
        for values in (
            [0, 0],
            [1, -1],
            [-2, 4, 3, 0, -9],
            [7, 1, 1, 1, 1],
            [1, -1, 2, -5, 9, 2],
        ):
            tail = sum(
                abs(sum(a * b for a, b in zip(values, s))) >= abs(sum(values))
                for s in product([-1, 1], repeat=len(values))
            )
            self.assertEqual(exact(values)[0], tail / 2 ** len(values))
        self.assertEqual(exact([1] * 12), (2 / 4096, 2 / 4096, 12))
        self.assertEqual(exact([1] * 72)[0], 2 / 2**72)

    def test_step_down(self):
        self.assertEqual(holm([0.02, 0.01, 0.7, 0.02]), [0.06, 0.04, 0.7, 0.06])
        self.assertTrue(all(x > 0.05 for x in holm([0] * 19 + [2 / 4096] * 233)[19:]))

    def test_clusters(self):
        d = paired([1, -1, 3], [2, 4, 6], ["a", "a", "b"])
        self.assertEqual((d["units"], d["nonzero"], d["delta"]), (2, 1, 25))
        self.assertEqual((d["lo"], d["hi"]), (0, 50))
        with self.assertRaises(ValueError):
            paired([1, 2], [3])


class Script(unittest.TestCase):
    def test_shared_spelling(self):
        from orthography import orthography

        r = orthography("sr", "Љиљана, Његош и Џез!", "Ljiljana, Njegoš i Džez!")
        self.assertEqual(r["latin_edits"], 0)
        self.assertEqual(r["mismatch"], 1)
        self.assertEqual(orthography("sr", "реч", "reč!")["latin_edits"], 0)
        self.assertEqual(orthography("sr", "реч", "rec")["latin_edits"], 1)
        self.assertEqual(orthography("ru", "реч", "reč")["latin_n"], 0)


class IndependentDistance(unittest.TestCase):
    def test_trimmed_dp(self):
        from audit_followup import distance
        from rapidfuzz.distance import Levenshtein

        values = ["".join(seq) for n in range(5) for seq in product("ab", repeat=n)]
        for a, b in product(values, repeat=2):
            self.assertEqual(distance(a, b), Levenshtein.distance(a, b))
        self.assertEqual(distance(["a", "b", "c"], ["a", "c"]), 1)
