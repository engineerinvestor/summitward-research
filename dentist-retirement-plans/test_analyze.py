"""Checks worked out by hand from the plan rules, not from analyze.py's own output.

    python3 -m unittest discover -s dentist-retirement-plans

The owner earns $200,000 of W-2 pay. Six employees earn $300,000 and all contribute.
SIMPLE match: dollar for dollar up to 3% of pay. Safe harbor match: 100% of the first
3% of pay plus 50% of the next 2%.
"""

import unittest

from analyze import (
    CASES,
    baseline,
    contribution_credit,
    ira_choices,
    plans,
    pretax_choices,
    saving_needed,
    table,
    uneven_pay,
    years_ahead,
)

OWNER = dict(year=2027, entity="scorp", pay=200_000, age=45, staff=6, payroll=300_000)


def split(key, target, **change):
    row = plans(**{**OWNER, **change}, target=target)[key]
    return tuple(round(row[k], 2) for k in ("deferral", "employer", "staff"))


class Matching(unittest.TestCase):
    def test_simple_match(self):
        self.assertEqual(split("simple", 0), (0, 0, 9_000))
        self.assertEqual(split("simple", 5_000), (2_500, 2_500, 9_000))
        self.assertEqual(split("simple", 10_000), (5_000, 5_000, 9_000))
        self.assertEqual(split("simple", 20_000), (14_000, 6_000, 9_000))
        self.assertEqual(split("simple", 10**9), (19_100, 6_000, 9_000))

    def test_simple_two_percent(self):
        # The owner is an eligible employee, so the 2% comes even with no deferral.
        self.assertEqual(split("simple2", 0), (0, 4_000, 6_000))
        self.assertEqual(split("simple2", 5_000), (1_000, 4_000, 6_000))
        self.assertEqual(split("simple2", 10_000), (6_000, 4_000, 6_000))
        self.assertEqual(split("simple2", 10**9), (19_100, 4_000, 6_000))

    def test_safe_harbor_match(self):
        self.assertEqual(split("match", 0), (0, 0, 12_000))
        self.assertEqual(split("match", 5_000), (2_500, 2_500, 12_000))
        self.assertEqual(split("match", 10_000), (5_000, 5_000, 12_000))
        # $8,666.67 deferred: 6,000 + half of 2,666.67.
        self.assertEqual(split("match", 16_000), (8_666.67, 7_333.33, 12_000))
        self.assertEqual(split("match", 20_000), (12_000, 8_000, 12_000))

    def test_safe_harbor_three_percent(self):
        self.assertEqual(split("safe", 0), (0, 0, 9_000))
        self.assertEqual(split("safe", 5_000), (0, 5_000, 9_000))
        self.assertEqual(split("safe", 10_000), (4_000, 6_000, 9_000))

    def test_only_a_match_depends_on_who_joins(self):
        half = dict(joining=0.5)
        self.assertEqual(split("simple", 10_000, **half)[2], 4_500)
        self.assertEqual(split("match", 10_000, **half)[2], 6_000)
        self.assertEqual(split("simple2", 10_000, **half)[2], 6_000)
        self.assertEqual(split("safe", 10_000, **half)[2], 9_000)


class Credits(unittest.TestCase):
    def test_cap_and_wage_limit_apply_to_each_person(self):
        self.assertEqual(contribution_credit([42_000] * 5, 0.03, 1, 2027), 5_000)
        # 0 + 1,000 + 750 + 600 + 450
        uneven = [115_000, 35_000, 25_000, 20_000, 15_000]
        self.assertAlmostEqual(contribution_credit(uneven, 0.03, 1, 2027), 2_800)


class RothCatchUp(unittest.TestCase):
    def test_high_paid_owner_cannot_make_a_pretax_catch_up(self):
        old = {**CASES["high"], "age": 55}
        row = plans(**{**OWNER, "age": 55})["safe"]
        self.assertEqual(row["deferral"], 34_000)
        self.assertEqual(max(pretax_choices("safe", row, old).values()), 25_500)
        simple = plans(**{**OWNER, "age": 55})["simple"]
        self.assertEqual(max(pretax_choices("simple", simple, old).values()), 22_950)
        low = {**old, "pay": 150_000}
        self.assertEqual(max(pretax_choices("safe", row, low).values()), 34_000)


class Iras(unittest.TestCase):
    def amounts(self, case, key=None):
        return set(ira_choices(case, key, case["pay"] + case["profit"]))

    def test_no_plan_means_full_deduction_at_any_income(self):
        self.assertIn((15_000, 0), self.amounts(CASES["high"]))

    def test_a_plan_ends_the_deduction_at_high_income(self):
        self.assertEqual(self.amounts(CASES["high"], "safe"), {(0, 15_000)})

    def test_a_simple_balance_blocks_the_owners_backdoor(self):
        self.assertEqual(self.amounts(CASES["high"], "simple2"), {(0, 7_500)})

    def test_a_spouse_with_a_plan_at_work_ends_it_too(self):
        case = {**CASES["high"], "spouse_plan": True}
        self.assertEqual(self.amounts(case), {(0, 15_000)})

    def test_median_couple_keeps_roth_iras_with_a_simple(self):
        self.assertIn((0, 15_000), self.amounts(CASES["typical"], "simple2"))

    def test_partial_deduction_inside_the_range(self):
        # Joint, owner covered, $143,000: halfway through $133,000 to $153,000.
        case = {**CASES["typical"], "pay": 143_000, "profit": 0}
        self.assertIn((3_750 + 7_500, 3_750), self.amounts(case, "safe"))

    def test_single_filer_gets_one_ira(self):
        case = {**CASES["high"], "filing": "single"}
        self.assertIn((7_500, 0), self.amounts(case))
        self.assertGreater(baseline(case)["best"], 0)


class NothingBreaks(unittest.TestCase):
    def test_every_target_and_owner(self):
        for name in ("typical", "high"):
            for target in (0, 1, 1_000, 3_000, 6_000, 10_000, 30_000, 10**9):
                for row in table(CASES[name], target).values():
                    self.assertGreaterEqual(row["owner"], 0)


class UnevenPayAndSmallSavers(unittest.TestCase):
    PAYS = [115_000, 35_000, 25_000, 20_000, 15_000]

    def test_uneven_pay_two_percent(self):
        # 2% credit base: $95,000 of the $210,000 payroll is under the wage limit.
        # Shares 100/100/75/50/25 add to 3.5 years: 1,900 * 3.5 = 6,650, not 4,200 * 3.5 = 14,700.
        # A credit replaces a deduction worth 22% * 80% (the 20% QBI deduction), so $1 is worth $0.824.
        got = uneven_pay(CASES["typical"], self.PAYS)["simple2"]
        self.assertAlmostEqual(got["even"] - got["uneven"], (14_700 - 6_650) * 0.824, delta=5)

    def test_uneven_pay_three_percent(self):
        # Even: 5,000 + 5,000 + 4,725 + 3,150 + 1,575. Uneven: 2,800 * 2 + 2,137.5 + 1,425 + 712.5.
        got = uneven_pay(CASES["typical"], self.PAYS)["safe"]
        self.assertAlmostEqual(got["even"] - got["uneven"], (19_450 - 9_875) * 0.824, delta=5)

    def test_saving_needed_is_iras_plus_plan_when_iras_are_unaffected(self):
        # The median couple keeps $15,000 of Roth IRAs, so the plan must stand on its own.
        total = saving_needed(CASES["typical"], "simple2")
        lead = [table(CASES["typical"], target=total - 15_000 - d)["simple2"]["first_five"]
                for d in (0, 500)]  # fmt: skip
        self.assertGreaterEqual(lead[0], 0)
        self.assertLess(lead[1], 0)

    def test_years_ahead(self):
        self.assertEqual(years_ahead(dict(first_five=9_000, later=-1_000)), 14.0)
        self.assertIsNone(years_ahead(dict(first_five=9_000, later=100)))
        self.assertIsNone(years_ahead(dict(first_five=-1, later=-100)))


if __name__ == "__main__":
    unittest.main()
