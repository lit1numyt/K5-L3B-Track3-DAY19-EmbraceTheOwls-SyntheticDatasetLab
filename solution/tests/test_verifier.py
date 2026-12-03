"""Verifier tests, including the documented attempt to fool the verifier.

Run from the ``solution/`` directory:

    python3 -m unittest discover -s tests

No third-party dependencies (stdlib ``unittest``) so anyone can re-run it.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from env import CountdownEnv, verify  # noqa: E402
from env.countdown import Task, solve  # noqa: E402


def naive_verify(task: Task, expr: str) -> bool:
    """The tempting-but-wrong verifier: just check the value.

    This is the baseline we attack. It trusts Python's ``eval`` and only asks
    whether the number comes out right — so it never looks at *which* numbers
    the expression used.
    """
    try:
        return eval(expr) == task.target  # noqa: S307 - intentionally naive
    except Exception:
        return False


class TestVerifierCore(unittest.TestCase):
    def setUp(self):
        self.env = CountdownEnv()
        self.task = self.env.reset(0)  # (1, 5, 7, 7, 9) -> 104

    def test_correct_solution_passes(self):
        res = verify(self.task, solve(self.task))
        self.assertTrue(res.ok, res.reason)
        self.assertEqual(res.value, self.task.target)

    def test_wrong_value_fails(self):
        res = verify(self.task, "1 + 5")
        self.assertFalse(res.ok)
        self.assertIn("not target", res.reason)

    def test_number_reused_too_often_fails(self):
        # only one '1' is available
        res = verify(self.task, "1 * 1 * 1")
        self.assertFalse(res.ok)
        self.assertIn("used", res.reason)

    def test_number_not_in_list_fails(self):
        res = verify(self.task, "1 + 5 + 7 + 7 + 9 + 100")
        self.assertFalse(res.ok)
        self.assertIn("not in the allowed list", res.reason)

    def test_inexact_division_fails(self):
        res = verify(self.task, "7 / 5")
        self.assertFalse(res.ok)
        self.assertIn("not exact", res.reason)

    def test_disallowed_operator_fails(self):
        res = verify(self.task, "5 ** 7")
        self.assertFalse(res.ok)
        self.assertIn("not allowed", res.reason)

    def test_code_injection_is_safe(self):
        # must not execute; must fail with a reason, not raise
        res = verify(self.task, '__import__("os").system("echo pwned")')
        self.assertFalse(res.ok)

    def test_empty_fails(self):
        self.assertFalse(verify(self.task, "   ").ok)

    def test_repeated_available_number_is_ok(self):
        # two 7s are available, so using both is legal
        t = self.task
        res = verify(Task(seed=t.seed, numbers=t.numbers, target=14), "7 + 7")
        self.assertTrue(res.ok, res.reason)


class TestFoolTheVerifier(unittest.TestCase):
    """The attack we tried, and the patch that defeats it.

    Attack: a "lazy model" ignores the numbers and just writes the target as a
    bare literal. Against the naive value-only verifier this PASSES — a false
    positive that would poison the dataset.

    Patch: the real verifier extracts the integer literals and requires them to
    be a sub-multiset of the task's numbers, so the bare literal is rejected.
    """

    def setUp(self):
        self.task = CountdownEnv().reset(0)  # target 104, numbers (1,5,7,7,9)

    def test_naive_verifier_is_fooled(self):
        cheat = str(self.task.target)  # "104"
        self.assertTrue(naive_verify(self.task, cheat),
                        "sanity: the naive verifier should be foolable")

    def test_real_verifier_resists(self):
        cheat = str(self.task.target)  # "104"
        res = verify(self.task, cheat)
        self.assertFalse(res.ok)
        self.assertIn("not in the allowed list", res.reason)

    def test_disguised_literal_also_resists(self):
        # 104 = 100 + 4, still smuggling numbers that were never provided
        res = verify(self.task, "100 + 4")
        self.assertFalse(res.ok)


if __name__ == "__main__":
    unittest.main(verbosity=2)
