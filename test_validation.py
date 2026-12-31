"""Model-free cross-checks, including deliberately corrupted inputs."""

import copy
import itertools
import math
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

import numpy as np

from validation import (
    ablation,
    choices,
    estimates,
    grouped,
    mixture,
    recheck,
    robustness,
    shared,
    unobserved,
)
from validation.results import check_call, manifest
from validation.tables import (
    EMPTY,
    check_edits,
    decision,
    errors,
    keyed,
    suppressed,
    totals,
)


class Unobserved(unittest.TestCase):
    def test_control_subsets_against_all_bounded_removals(self):
        for values in ([-2], [0, 1, 0, -1], [1, -1, 5, 3, -9, 2, 4], [5] * 5):
            for k, n, lo, hi in unobserved.extrema(values):
                means = [
                    F(sum(subset), len(subset))
                    for size in range(len(values) - k, len(values) + 1)
                    for subset in itertools.combinations(values, size)
                ]
                self.assertEqual((F(lo, n), F(hi, n)), (min(means), max(means)))
        with self.assertRaises(ValueError):
            list(unobserved.extrema([]))

    def test_group_maximum_against_all_set_partitions(self):
        def partitions(values, cap):
            if not values:
                yield ()
                return
            # Fix the first member, enumerate its companions, then recurse.
            for size in range(min(cap, len(values))):
                for chosen in itertools.combinations(range(1, len(values)), size):
                    rest = [x for j, x in enumerate(values) if j and j not in chosen]
                    total = values[0] + sum(values[j] for j in chosen)
                    for groups in partitions(rest, cap):
                        yield (total, *groups)

        for values in (
            [0],
            [1, -1],
            [-7, 1, 0, 0, 3, 3],
            [-2, 7, 5, -1, 5, -3, -2, -9],
            [1, 3, 4, 8, 7, 2],
        ):
            for cap in range(1, len(values) + 1):
                expected = max(
                    sum(x * x for x in sums) for sums in partitions(values, cap)
                )
                self.assertEqual(unobserved.max_energy(values, cap), expected)
        for cap in (0, -1, 2.5):
            with self.assertRaises(ValueError):
                unobserved.max_energy([0], cap)

    def test_scale_normalization_and_zero(self):
        d = [50, -5, 1, -7, 6, 0, 0, 6, 3]
        n = [12, 27, 13, 9, 5, 27, 5, 50, 27]
        rows = list(unobserved.scale_curve(d, n))
        self.assertEqual([x["max_ids"] for x in rows], [1, 2, 4, 8, 9])
        self.assertAlmostEqual(
            rows[0]["maximum_scale"] * math.sqrt(9 / 8),
            robustness.linearization(d, n, list(range(9)))["se"],
        )
        zero = list(unobserved.scale_curve([2, 4, 6], [1, 2, 3]))
        self.assertTrue(
            all(x["maximum_scale"] == 0 and x["max_factor"] == "" for x in zero)
        )
        with self.assertRaises(ValueError):
            list(unobserved.scale_curve([1, 1], [1, 0]))


class MeasurementChoices(unittest.TestCase):
    def test_scoring_uses_the_same_positive_denominators(self):
        # Rate over all words and mean over recordings favor opposite systems.
        left = [[2, 2, 0, 0, 1], [12, 12, 0, 0, 1]]
        right = [[2, 2, 0, 0, 0], [12, 12, 0, 0, 4]]
        pooled = choices.gap(left, right)
        equal = choices.gap(left, right, "equal")
        self.assertEqual((pooled, equal), (F(-100, 7), F(25, 2)))
        self.assertEqual(choices.classify(pooled, equal), "reverse")
        self.assertEqual(choices.classify(pooled, 0), "tie")
        self.assertEqual(choices.classify(equal, F(1, 10**35)), "same")
        self.assertEqual(choices.classify(equal, -F(1, 10**35)), "reverse")
        with self.assertRaises(ValueError):
            choices.gap(left, list(reversed(right)))
        with self.assertRaises(ValueError):
            choices.gap([], [])
        with self.assertRaises(ValueError):
            choices.gap([[0] * 5], [[0] * 5])

    def test_observed_choices_include_both_ends_but_can_skip_zero(self):
        cases = [
            [{3, -2}, {1, 2}, {5}],
            [{2, 4, 7}, {-3}],
            [{0}],
            [{-11, -1}, {4}],
            [{-1, 1}, {-1, 1}],
        ]
        for opts in cases:
            self.assertEqual(
                choices.reachable(opts), {sum(row) for row in itertools.product(*opts)}
            )
        self.assertNotIn(0, choices.reachable([{-11, -1}, {4}]))
        with self.assertRaises(ValueError):
            choices.reachable([{1}, set()])

    def test_partially_repeated_pair(self):
        def call(i, e):
            return {"id": i, "kept": {"cer": [7, 7, 0, 0, e]}}

        data = {
            "a": {"i": call("i", 1), "j": call("j", 4)},
            "b": {"i": call("i", 3), "j": call("j", 5)},
        }
        diag = {
            "a": {("reverse", "i"): call("i", 7), ("stream", "i"): call("i", 1)},
            "b": {},
        }

        def result():
            return choices.replay("fr", "a", "b", "cer", ["i", "j"], data, diag)

        r = result()
        self.assertEqual(
            (r["with_diagnostics"], r["distinct_choices"], r["units"]), (1, 1, 14)
        )
        self.assertEqual(
            (r["observed"], r["min"], r["max"], r["reachable"]), (-3, -3, 3, 2)
        )
        self.assertEqual((r["opposite_possible"], r["tie_possible"]), (1, 0))
        diag["b"] = {("reverse", "i"): call("i", 6), ("stream", "i"): call("i", 0)}
        self.assertEqual(result()["tie_possible"], 1)
        del diag["a"]["stream", "i"]
        with self.assertRaises(ValueError):
            result()


class SharedReference(unittest.TestCase):
    def test_same_string_for_every_rival(self):
        # Exhaust the short binary strings, including empty hypotheses and replacements.
        def edit(a, b):
            row = list(range(len(b) + 1))
            for i, x in enumerate(a):
                out = [i + 1]
                for j, y in enumerate(b):
                    out.append(min(row[j] + (x != y), row[j + 1] + 1, out[-1] + 1))
                row = out
            return row[-1]

        vocab = [
            "".join(x) for k in range(4) for x in itertools.product("ab", repeat=k)
        ]
        distance = {(a, b): edit(a, b) for a, b in itertools.product(vocab, repeat=2)}
        for original, tiny in itertools.product(vocab[1:], vocab):
            for sign in (-1, 1):
                rows = {
                    hyp: (
                        sign * (1 + i % 3) * (-1) ** i,
                        distance[hyp, original],
                        distance[tiny, original],
                        distance[hyp, tiny],
                    )
                    for i, hyp in enumerate(vocab)
                }
                omit, possible, upper, at_tiny = shared.joint(rows)
                covered = set()
                for replacement in vocab:
                    y = distance[replacement, original] - distance[replacement, tiny]
                    achieved = set()
                    for h, (total, e, t, c) in rows.items():
                        new = (
                            total
                            - (e - t)
                            + distance[h, replacement]
                            - distance[tiny, replacement]
                        )
                        if new * total <= 0:
                            achieved.add(h)
                            lo, hi = shared.interval(total, e, t, c)
                            self.assertLessEqual(lo, y)
                            self.assertLessEqual(y, hi)
                    self.assertLessEqual(len(achieved), upper)
                    covered.update(achieved)
                    if replacement == tiny:
                        self.assertEqual(achieved, at_tiny)
                self.assertEqual(covered, possible)
                self.assertTrue(omit <= possible)

    def test_interval_overlap_and_incompatible_targets(self):
        # The Polish historical example. Each can lose its lead, never both at once.
        a = (13, 12, 16, 21)
        b = (-31, 2, 16, 18)
        self.assertEqual(shared.interval(*a), (-16, -5))
        self.assertEqual(shared.interval(*b), (15, 16))
        omit, possible, high, witness = shared.joint({"global": a, "large": b})
        self.assertEqual(
            (omit, possible, high, witness), (set(), {"global", "large"}, 1, {"large"})
        )
        self.assertEqual(shared.overlap([(0, 2), (-1, 0), (0, 0)]), 3)
        self.assertEqual(shared.overlap([]), 0)
        with self.assertRaises(ValueError):
            shared.interval(0, 2, 1, 1)
        with self.assertRaises(ValueError):
            shared.interval(1, 1, 4, 1)
        with self.assertRaises(ValueError):
            shared.joint({"a": a, "b": (-31, 2, 15, 17)})

    def test_upper_need_not_equal_pivot_witness(self):
        # Using Tiny as a reference need not be optimal for a positive gap.
        _, _, upper, lower = shared.joint({"a": (1, 1, 0, 1)})
        self.assertEqual((upper, len(lower)), (1, 0))


class GroupedAssignments(unittest.TestCase):
    @staticmethod
    def partitions(values, cap):
        if not values:
            yield []
            return
        for blocks in GroupedAssignments.partitions(values[1:], cap):
            yield [[values[0]], *blocks]
            for i, members in enumerate(blocks):
                if len(members) < cap:
                    yield [*blocks[:i], [*members, values[0]], *blocks[i + 1 :]]

    @staticmethod
    def magnitudes(sums):
        return [abs(sum(a)) for a in itertools.product(*[(w, -w) for w in sums])]

    def test_convex_envelope_for_every_partition_and_sign_assignment(self):
        # Check the proof pointwise at EVERY integer q up to the full support.
        from collections import Counter

        for d in [
            [0],
            [1],
            [-1, 1],
            [2, 2, 2],
            [-4, 1, 2, 3],
            [4, -1, 2, 3, 0],
            [-9, 0, -2, 6, 3, -2],
            [8, -1, 2, 4, -2, 5],
            [3, 7, 6, 9, 11, 13, -2],
        ]:
            T = abs(sum(d))
            for cap, _, feasible, q, convex, witness, low, high in grouped.bounds(d):
                target = grouped.blocks(d, cap)
                ways = grouped.magnitudes(target)
                xs = self.magnitudes(target)
                self.assertEqual(ways, Counter(xs))
                self.assertLessEqual(witness, cap)
                self.assertEqual(feasible, F(sum(t >= T for t in xs), len(xs)))

                def cost(v, c):
                    return sum(max(0, x - c) for x in v)

                self.assertEqual(
                    convex,
                    min([F(1)] + [F(cost(xs, k), len(xs) * (T - k)) for k in range(T)]),
                )
                if q is not None:
                    self.assertEqual(convex, F(cost(xs, q), len(xs) * (T - q)))
                knots = range(sum(map(abs, d)) + 1)
                expected = [cost(xs, k) for k in knots]
                maximum = F(0)
                for part in self.partitions(d, cap):
                    ys = self.magnitudes([sum(g) for g in part])
                    for j, ceiling in enumerate(expected):
                        self.assertLessEqual(cost(ys, j) * len(xs), ceiling * len(ys))
                    maximum = max(maximum, F(sum(t >= T for t in ys), len(ys)))
                self.assertLessEqual(low, maximum)
                self.assertLessEqual(maximum, high)
                self.assertLessEqual(high, convex)
                self.assertGreaterEqual(
                    F(grouped.decimal(high, grouped.ROUND_CEILING)), high
                )
                self.assertLessEqual(F(grouped.decimal(low, grouped.ROUND_FLOOR)), low)

    def test_extreme_grouping_does_not_maximize_discontinuous_tail(self):
        d = [-4, 1, 2, 3]
        first, second, _ = grouped.bounds(d)
        self.assertEqual(first[2], F(7, 8))
        self.assertEqual(second[2], F(3, 4))
        self.assertEqual(second[-1], F(1))
        with self.assertRaises(ValueError):
            grouped.blocks(d, 0)
        with self.assertRaises(ValueError):
            grouped.hinge({2: 1}, 1)


class BlindPackets(unittest.TestCase):
    def test_first_pass_lock_and_ambiguity(self):
        from validation import listening as lab
        from validation.tables import save_json, write_csv

        # Tiny, artificial forms only. No real study identifiers, words or responses.
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            key = {}
            for topic in ["controls", "en", "it"]:
                for role in ["A", "B"]:
                    who = topic + "-" + role
                    key[who] = {"one": "example1", "two": "example2"}
                    path = d / "packets" / who / "responses.csv"
                    write_csv(
                        path,
                        [
                            {
                                "code": "one",
                                "speech": "unclear",
                                "verbatim": "",
                                "uncertainty": "",
                            },
                            {
                                "code": "two",
                                "speech": "speech",
                                "verbatim": "example",
                                "uncertainty": "",
                            },
                        ],
                    )
            save_json(d / "private-key.json", key)
            first = lab.first_pass(d, key)
            save_json(d / "private-first-pass.json", first)
            self.assertEqual(
                lab.require_original_pass(d, key)["decisions"]["en"],
                {"example1": "adjudication required", "example2": "speech"},
            )
            f = d / "packets" / "en-B" / "responses.csv"
            f.write_text(f.read_text().replace("example", "modified"))
            with self.assertRaises(ValueError):
                lab.require_original_pass(d, key)
            for bad in ["", "no speech", "speech"]:
                write_csv(
                    f,
                    [
                        {
                            "code": "one",
                            "speech": bad,
                            "verbatim": "x" if bad == "no speech" else "",
                            "uncertainty": "",
                        },
                        {
                            "code": "two",
                            "speech": "unclear",
                            "verbatim": "",
                            "uncertainty": "",
                        },
                    ],
                )
                with self.assertRaises(ValueError):
                    lab.first_pass(d, key)

    def test_second_pass_choice_preserves_blinding(self):
        from validation.listening import classify, option_hash

        key = {"x": {"first": "other", "options": option_hash("one", "two")}}
        row = {"code": "x", "A": "one", "B": "two", "closer": "A"}
        self.assertEqual(classify(row, key), "other")
        self.assertEqual(classify({**row, "closer": "B"}, key), "raw")
        self.assertEqual(classify({**row, "closer": "neither"}, key), "neither")
        for changed in ({"A": "two", "B": "one"}, {"A": "changed"}, {"closer": ""}):
            with self.assertRaises(ValueError):
                classify({**row, **changed}, key)


class Enumeration(unittest.TestCase):
    def test_signed_convolution_against_exhaustive_signs(self):
        for n in range(6):
            for v in itertools.combinations_with_replacement(range(-3, 4), n):
                nonzero = [x for x in v if x]
                tails = sum(
                    abs(sum(t * x for t, x in zip(sign, nonzero, strict=True)))
                    >= abs(sum(v))
                    for sign in itertools.product((-1, 1), repeat=len(nonzero))
                )
                self.assertEqual(recheck.probability(v), (tails, 2 ** len(nonzero)))
        self.assertEqual(recheck.probability([1] * 1400), (2, 2**1400))
        self.assertEqual(
            recheck.corrected([F(1, 20), F(1, 40), F(1, 40)]), [F(3, 40)] * 3
        )
        self.assertEqual(
            recheck.corrected([F(1), F(1, 20), F(1, 50)]), [F(1), F(1, 10), F(3, 50)]
        )

    def test_reversal_can_survive_omission_but_not_replacement(self):
        for sign in (1, -1):
            d = {0: 2 * sign, 1: sign}
            self.assertEqual(recheck.one_change(d, {0: 2, 1: 1}), (False, True))
            d[2] = 2 * sign
            self.assertEqual(recheck.one_change(d, {0: 2, 1: 1, 2: 2}), (False, False))
            d[2] = -2 * sign
            self.assertEqual(recheck.one_change(d, {0: 2, 1: 1, 2: 2}), (True, True))
            with self.assertRaises(ValueError):
                recheck.one_change(d, {0: 2, 1: 1, 2: 1})

    def test_manual_order_statistics(self):
        for data in ([0], [-2.0, 3.0, 7.5, 9.1], list(range(98))):
            for p in (0, 0.05 / 6, 0.025, 0.5, 0.975, 1 - 0.05 / 6, 1):
                self.assertAlmostEqual(
                    recheck.interpolate(data, p), float(np.quantile(data, p))
                )
        for data, p in (([], 0.5), ([1], 1.1)):
            with self.assertRaises(ValueError):
                recheck.interpolate(data, p)

    def test_all_sign_flips(self):
        for v in [
            [],
            [0, 0],
            [3],
            [-2, 1, 1],
            [1, 1, 0, -2, 4, 0, 3],
            [-3, 1, 1, 3, 1, 1],
        ]:
            sums = [
                sum(i * j for i, j in zip(v, sign))
                for sign in itertools.product([-1, 1], repeat=len(v))
            ]
            self.assertEqual(
                F(*estimates.flip(v)),
                F(sum(abs(x) >= abs(sum(v)) for x in sums), len(sums)),
            )
        n, den = estimates.flip([1] * 1400)
        self.assertEqual(n, 2)
        self.assertEqual(den, 2**1400)
        self.assertGreater(F(estimates.prob(F(n, den))), 0)

    def test_partitions(self):
        for n in [2, 4, 6, 8, 12]:
            for v in [
                [0] * n,
                [3] * n,
                [(i % 4) - 1 for i in range(n)],
                [-1, 1] * (n // 2),
            ]:
                products = []
                for sub in itertools.combinations(range(n), n // 2):
                    a = sum(v[i] for i in sub)
                    products.append(a * (sum(v) - a))
                self.assertEqual(
                    estimates.split_frequency(v),
                    (
                        sum(x < 0 for x in products),
                        products.count(0),
                        math.comb(n, n // 2),
                    ),
                )
        for v in ([], [1, 2, 3]):
            with self.assertRaises(ValueError):
                estimates.split_frequency(v)

    def test_shared_reference_choices(self):
        rng = np.random.default_rng(16)
        for _ in range(40):
            opts = [
                [(int(rng.integers(-8, 9)), int(rng.integers(1, 50))) for _ in range(2)]
                for _ in range(6)
            ]
            brute = [
                F(100 * sum(a for a, b in choices), sum(b for a, b in choices))
                for choices in itertools.product(*opts)
            ]
            self.assertEqual(
                estimates.gap_range(opts), (float(min(brute)), float(max(brute)))
            )
        for opts in [[], [[]], [[(2, 0)]], [[(-1, -2)]]]:
            with self.assertRaises(ValueError):
                estimates.gap_range(opts)

    def test_bootstrap_and_holm(self):
        v = [1, -3, 3, 0]
        n = [5, 6, 7, 9]
        rng = np.random.default_rng(45)
        simulated = []
        for _ in range(600):
            ix = rng.integers(0, len(v), size=len(v))
            simulated.append(100 * sum(v[i] for i in ix) / sum(n[i] for i in ix))
        q = np.quantile(simulated, [0.025, 0.975, 0.05 / 6, 1 - 0.05 / 6])
        np.testing.assert_allclose(
            list(estimates.boot(v, n, draws=600, seed=45).values()), q
        )
        with self.assertRaises(ValueError):
            estimates.tests([({}, v, n)])
        result = estimates.tests([({}, [1] * k, [5] * k) for k in [6, 9, 8]])
        self.assertEqual(
            [F(r["holm"]) for r in result], [F(1, 32), F(3, 256), F(1, 64)]
        )
        self.assertEqual([r["reject"] for r in result], [1, 1, 1])

    def test_label_budget(self):
        rng = np.random.default_rng(12)
        for _ in range(30):
            c = rng.integers(0, 8, size=6).tolist()
            d = [int(rng.integers(-ci, ci + 1)) for ci in c]
            result = robustness.robustness(d, c)
            self.assertEqual(result["gap"], sum(d))
            if not sum(d):
                self.assertEqual(result["replace_erase"], 0)
                self.assertIsNone(result["replace_reverse"])
                continue
            # Try every subset, and within it both endpoints for every replacement.
            flips, ties, drops, dropped_ties = [], [], [], []
            for assignment in itertools.product([-1, 0, 1], repeat=len(d)):
                k = sum(bool(j) for j in assignment)
                val = sum(j * y if j else x for j, x, y in zip(assignment, d, c))
                omit = sum(x for j, x in zip(assignment, d) if j == 0)
                if val * sum(d) < 0:
                    flips.append(k)
                if val * sum(d) <= 0:
                    ties.append(k)
                if omit * sum(d) < 0 and k < len(d):
                    drops.append(k)
                if omit * sum(d) <= 0 and k < len(d):
                    dropped_ties.append(k)
            for code, values in [
                ("replace_reverse", flips),
                ("replace_erase", ties),
                ("remove_reverse", drops),
                ("remove_erase", dropped_ties),
            ]:
                self.assertEqual(result[code], min(values, default=None))
        with self.assertRaises(ValueError):
            robustness.robustness([4], [3])
        self.assertIsNone(robustness.robustness([1] * 6, [1] * 6)["remove_erase"])

    def test_linearization(self):
        d, n = [3, 0, 1, -2], [5, 4, 3, 2]
        res = robustness.linearization(d, n, [0, 0, 1, 1])
        x = np.array(d) - sum(d) / sum(n) * np.array(n)
        self.assertAlmostEqual(
            res["se"], 100 * np.std(x, ddof=1) / np.sqrt(len(x)) / np.mean(n)
        )
        self.assertAlmostEqual(res["drop_batch_lo"], -20)
        self.assertAlmostEqual(res["drop_batch_hi"], 100 * 3 / 9)

    def test_source_regions(self):
        rates = {
            k: list(map(F, v))
            for k, v in {
                "a": [0, 1, 0],
                "b": [1, 0, 0],
                "c": [1, 1, 1],
                "d": [2, 2, 0],
            }.items()
        }
        self.assertEqual(mixture.region(rates, "a")[1], F(1, 2))
        self.assertEqual(mixture.region(rates, "b")[1], F(1, 2))
        self.assertEqual(mixture.region(rates, "c"), ([], 0))
        self.assertEqual(mixture.region(rates, "d"), ([(0, 0, 1)], 0))
        u = [F(1, 3)] * 3
        zero = [F(0)] * 3
        self.assertEqual(mixture.intersect(mixture.SIMPLEX, zero), mixture.SIMPLEX)
        self.assertEqual(mixture.intersect(mixture.SIMPLEX, u), [])


class Integrity(unittest.TestCase):
    def test_denominators_and_counts(self):
        for x in (
            [1, 0, 1, 2, 0],
            [2, 0, 0, 1, 0],
            [2, 0, 0, 2, -1],
            [0, 4, 4, 0, 1],
            [2, 2, 0, 0, 3],
            [4, 4, 0.0, 0, 0],
        ):
            with self.assertRaises(ValueError):
                check_edits(x)
        before = [[4, 4, 0, 0, 3], [12, 12, 0, 0, 12], [2, 6, 4, 0, 0]]
        after = [[n, 0, 0, n, 0] for n, *_ in before]
        info = suppressed(before, after)
        self.assertEqual(
            (info["blank_worse"], info["blank_tie"], info["blank_better"]), (1, 1, 1)
        )
        self.assertEqual(info["hits_emptied"], 3)
        self.assertEqual(totals(before)["edits"], sum(map(errors, before)))
        with self.assertRaises(ValueError):
            suppressed(before, after[:-1])
        with self.assertRaises(ValueError):
            suppressed(before, after[::-1])
        with self.assertRaises(ValueError):
            keyed([{"id": "x"}, {"id": "x"}], "id")

    def test_boundaries(self):
        scores = [
            (0.6, -1),
            (0.6001, -1),
            (0.6, -1.01),
            (0.8, -1.2),
            (None, -2),
            (0.7, None),
        ]
        self.assertEqual(
            list(map(decision, scores)),
            ["keep", "no_speech", "logprob", "both", "undefined", "undefined"],
        )
        masks = ablation.masks(scores)
        self.assertEqual(masks["defined"], (True, True, True, True, False, False))
        self.assertEqual(masks["logprob"], (True, True, False, False, False, False))
        self.assertEqual(masks["no_speech"], (True, False, True, False, False, False))
        self.assertEqual(masks["kept"], (True, False, False, False, False, False))
        self.assertEqual(ablation.erase_net([5, 0, -3, 2]), 1)
        self.assertEqual(ablation.erase_net([3, 0, 2, 2]), 3)
        self.assertEqual(ablation.erase_net([1, 0, -1]), 0)

    def test_corrupt_gate(self):
        r = {"id": "x", "pcm": "a" * 64, "panel": "keyboard_typing"}
        a = {
            "digest": "b" * 64,
            "wer": [0, 1, 1, 0, 0],
            "legacy": [0, 1, 1, 0, 0],
            "cer": [0, 2, 2, 0, 0],
        }
        b = {"digest": EMPTY, "wer": [0] * 5, "legacy": [0] * 5, "cer": [0] * 5}
        v = {
            "id": "x",
            "pcm": r["pcm"],
            "model": "turbo",
            "language": "en",
            "run": "main",
            "batch": 0,
            "returned": a,
            "kept": b,
            "library": a["digest"],
            "trace": "c" * 64,
            "attempts": 2,
            "confidence": [[0.2, -1.02]],
            "ablation": {
                k: {"digest": y["digest"], "wer": y["wer"]}
                for k, y in [("defined", a), ("no_speech", a), ("logprob", b)]
            },
        }

        def run(x):
            check_call("sounds", r, x, "turbo", "main", 0, "en", {})

        run(v)
        for corrupt in [
            lambda x: x.update(id="other"),
            lambda x: x.update(batch=1),
            lambda x: x.update(text="exposure"),
            lambda x: x.update(confidence=[[0.1, -1]]),
            lambda x: x["kept"].update(digest=x["returned"]["digest"]),
            lambda x: x["ablation"]["logprob"].update(digest=x["returned"]["digest"]),
            lambda x: x.update(confidence=[[float("nan"), None]]),
            lambda x: x["returned"].update(wer=[1, 1, 0, 0, 0]),
        ]:
            x = copy.deepcopy(v)
            corrupt(x)
            with self.assertRaises(ValueError):
                run(x)

    def test_rejected_manifest(self):
        base = Path("evidence/validation")
        self.assertEqual(len(manifest("panels", base)), 3561)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            name = "accounts.jsonl"
            s = (base / name).read_text()
            (dest / "accounts-counts.json").write_bytes(
                (base / "accounts-counts.json").read_bytes()
            )
            for tampered in [
                s.replace('"block":1,', '"block":2,', 1),
                s.replace('"panel":', '"client_id":"private","panel":', 1),
                s + s.splitlines()[0] + "\n",
            ]:
                (dest / name).write_text(tampered)
                with self.assertRaises(ValueError):
                    manifest("accounts", dest)


class Audits(unittest.TestCase):
    def test_disjoint_signals(self):
        from validation.anchors import control_summary

        stats = control_summary()
        self.assertEqual(len(stats), 10)
        self.assertEqual(stats["turbo"]["zero_words"], [2] * 4)
        self.assertEqual(stats["large"]["zero_words"], [0] * 4)
        self.assertEqual({x["speech_words"] for x in stats.values()}, {20})

    def test_duplicate_release_and_archive_join(self):
        import json
        import shutil

        from validation.exposure import audit
        from validation.tables import BASE, read_csv

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            flags = audit(BASE, out)
            rows = keyed(read_csv(out / "archive-comparison.csv"), "locale")
            self.assertEqual(len(flags["accounts", "pt"]), 1895)
            self.assertEqual(len(flags["fixie-ai", "pt"]), 17)
            self.assertTrue(flags["fixie-ai", "pt"] < flags["accounts", "pt"])
            self.assertEqual(rows["pt"]["retained"], "73")
            self.assertEqual(rows["pt"]["shared_train_dev"], "9464")
            self.assertEqual(rows["pt"]["shared_train_test"], "0")
            self.assertTrue(
                all(
                    x["published_train"] == x["mirror_train"]
                    for k, x in rows.items()
                    if k != "pt"
                )
            )
            for f in (
                "accounts.jsonl",
                "panels.jsonl",
                "accounts-counts.json",
                "panels-counts.json",
                "archive-audit.json",
                "pt-partitions.json",
            ):
                shutil.copy(BASE / f, out / f)
            overlap = json.loads((BASE / "overlap-records.json").read_text())
            overlap[0]["matches"]["file"].append("outside")
            (out / "overlap-records.json").write_text(json.dumps(overlap))
            with self.assertRaises(ValueError):
                audit(out, out)

    def test_field_inventory_coverage_and_bad_counts(self):
        import shutil

        from validation import fields
        from validation.tables import BASE, write_csv

        rows = fields.validate()
        self.assertEqual(
            sum(
                int(r["readings"])
                for (q, a, b), r in rows.items()
                if a == "test" and b == "all"
            ),
            51920,
        )
        self.assertEqual(
            sum(
                int(r["character"])
                for (q, a, b), r in rows.items()
                if a == "test" and b == "all"
            ),
            2070,
        )
        self.assertEqual(
            [
                rows["en", "test", "all"][k]
                for k in ("legacy", "lexical", "lexical_prompts")
            ],
            ["74", "2", "1"],
        )
        self.assertEqual(rows["en", "test", "study"]["lexical"], "0")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for name in ("source-audit.json", "panels.jsonl", "overlap-records.json"):
                shutil.copy(BASE / name, out / name)
            rows["sr", "test", "study"]["character"] = "0"
            write_csv(out / "field-inventory.csv", rows.values())
            with self.assertRaises(ValueError):
                fields.validate(out)

    def test_second_distribution_requires_consistent_matches(self):
        import json
        import shutil

        from validation.exposure import second_partition
        from validation.tables import BASE

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            shutil.copy(BASE / "accounts.jsonl", out / "accounts.jsonl")
            release = keyed(
                json.loads((BASE / "archive-audit.json").read_text())["locales"],
                "locale",
            )["pt"]
            source = keyed(
                json.loads((BASE / "overlap-records.json").read_text()),
                "arm",
                "panel",
                "split",
            )
            for key in (
                "file",
                "client",
                "normalized",
                "linked_sentence_id",
                "literal",
                "rows",
                "same_three_fields",
            ):
                data = json.loads((BASE / "pt-partitions.json").read_text())
                train = data["partitions"]["train"]
                if key in train:
                    train[key] += 1
                else:
                    train["matches"][key].append("outside")
                (out / "pt-partitions.json").write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    second_partition(out, release, source)

    def test_exactly_one_held_out_client(self):
        from validation.tables import BASE, json_lines

        rows = list(json_lines(BASE / "accounts.jsonl"))
        self.assertEqual(len(rows), 9834)
        self.assertTrue(
            all(
                len({x[key] for x in rows}) == len(rows)
                for key in ("block", "id", "normalized", "pcm")
            )
        )


if __name__ == "__main__":
    unittest.main()
