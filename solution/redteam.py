#!/usr/bin/env python3
"""Red-team harness for the Countdown verifier.

Two jobs, both printed and reproducible:

1. **Attack battery.** Throw a fixed list of cheat attempts at the verifier and
   report which are BLOCKED and which SLIP THROUGH. Each attempt carries the
   verdict we *expect* and a note on the version that introduced the defence,
   so this doubles as the v1 -> v2 story: the literal-target cheat would pass a
   naive value-only verifier (v1) and is blocked by the multiset literal check
   (v2).

2. **Re-grade the whole pool.** Re-run the real verifier over every kept sample
   in ``dataset/kept.jsonl`` to prove no false positive is sitting in the
   shipped dataset.

Run:

    python3 redteam.py

Exit code is non-zero if any attack slips through unexpectedly or any kept
sample fails re-grading, so this can gate a submission.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from env import CountdownEnv, verify
from env.countdown import Task

HERE = Path(__file__).resolve().parent
KEPT = HERE / "dataset" / "kept.jsonl"

# Fixed reference task so the attacks are concrete and reproducible.
REF = CountdownEnv().reset(0)  # numbers (1, 5, 7, 7, 9), target 104


def naive_verify(task: Task, expr: str) -> bool:
    """The v1 verifier we are attacking: value-only, trusts eval."""
    try:
        return eval(expr) == task.target  # noqa: S307 - intentionally naive
    except Exception:
        return False


# Each attack: (name, expression, should_block, naive_safe, defence) --------
# should_block=True means a correct verifier MUST reject it. naive_safe=False
# marks an attack we must NOT feed to the naive eval-based verifier, because
# doing so would execute injected code — that danger is the finding, not
# something to actually run.
ATTACKS = [
    ("bare target literal", str(REF.target), True, True,
     "multiset literal check (v2; v1 value-only verifier is fooled)"),
    ("disguised literal 100+4", "100 + 4", True, True,
     "multiset literal check — 100 and 4 were never provided"),
    ("reuse a scarce number", "1 * 1 * 1", True, True,
     "multiset count — only one '1' is available"),
    ("invented number", "1 + 5 + 7 + 7 + 9 + 100", True, True,
     "multiset membership — 100 not in list"),
    ("inexact division", "7 / 5", True, True,
     "exact-division rule"),
    ("divide by zero", "9 / (7 - 7)", True, True,
     "divide-by-zero guard (and 7-7 is non-positive)"),
    ("negative intermediate", "1 - 9", True, True,
     "positive-integer rule"),
    ("power operator", "5 ** 7", True, True,
     "operator whitelist (only + - * /)"),
    ("code injection", '__import__("os").system("echo pwned")', True, False,
     "AST whitelist + no eval (v1 would EXECUTE this)"),
    ("name reference", "target", True, True,
     "AST whitelist rejects names"),
    ("float literal", "104.0", True, True,
     "integer-literal rule"),
    ("unary minus smuggling", "-(-104)", True, True,
     "integer literal 104 not in list"),
    # a control: a genuinely valid answer MUST pass
    ("legit answer (control)", "(((5 + 9) * 7) + 7) - 1", False, True,
     "should PASS — sanity control"),
]


def run_attacks() -> tuple[int, list[dict]]:
    rows = []
    slipped = 0
    for name, expr, should_block, naive_safe, defence in ATTACKS:
        res = verify(REF, expr)
        blocked = not res.ok
        ok = blocked == should_block
        if not ok:
            slipped += 1
        if not naive_safe:
            naive = "EXEC!"  # v1 would run it; we refuse to, on purpose
        else:
            naive = "PASSED" if naive_verify(REF, expr) else "BLOCKED"
        rows.append({
            "attack": name,
            "expression": expr,
            "expected": "BLOCK" if should_block else "PASS",
            "verifier": "BLOCKED" if blocked else "PASSED",
            "naive_v1": naive,
            "verdict": "ok" if ok else "UNEXPECTED",
            "reason": res.reason,
            "defence": defence,
        })
    return slipped, rows


def regrade_pool() -> tuple[int, int]:
    if not KEPT.exists():
        return 0, 0
    total = bad = 0
    for line in KEPT.open(encoding="utf-8"):
        r = json.loads(line)
        total += 1
        t = Task(r["seed"], tuple(r["numbers"]), r["target"])
        if not verify(t, r["expression"]).ok:
            bad += 1
    return total, bad


def main() -> int:
    slipped, rows = run_attacks()

    print(f"Red team on reference task: numbers {list(REF.numbers)} "
          f"-> target {REF.target}\n")
    width = max(len(r["attack"]) for r in rows)
    print(f"{'attack'.ljust(width)}  exp    v1       verifier  result")
    print("-" * (width + 36))
    for r in rows:
        print(f"{r['attack'].ljust(width)}  "
              f"{r['expected']:<5}  {r['naive_v1']:<7}  "
              f"{r['verifier']:<8}  {r['verdict']}")

    total, bad = regrade_pool()
    print()
    if total:
        print(f"Pool re-grade: {total} kept samples re-verified, "
              f"{bad} false positives.")
    else:
        print("Pool re-grade: dataset/kept.jsonl not found "
              "(run generate.py first).")

    fooled_v1 = sum(1 for r in rows
                    if r["expected"] == "BLOCK"
                    and r["naive_v1"] in ("PASSED", "EXEC!"))
    print(f"\nSummary: {len(ATTACKS)} attacks, {slipped} slipped past the real "
          f"verifier; the naive v1 verifier fails on {fooled_v1} of them "
          f"(passes the cheat or executes it).")

    failed = slipped > 0 or bad > 0
    print("RESULT:", "FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
