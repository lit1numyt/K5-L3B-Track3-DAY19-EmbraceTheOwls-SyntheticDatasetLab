#!/usr/bin/env python3
"""Generate and filter a Countdown dataset.

Pipeline: for each task (seed), a *noisy model* proposes candidate expressions;
the verifier judges each; passing (task, expression) pairs are kept and failures
are logged with their reason. Everything is seeded, stdlib-only and free, so the
counts in ``dataset/stats.json`` can be reproduced exactly:

    python3 generate.py            # writes dataset/{kept,rejected_samples}.jsonl, stats.json
    python3 generate.py --tasks 300 --candidates 4 --p-correct 0.6

The noisy model is deliberately *not* perfect. ``--p-correct`` sets how often it
genuinely solves the task; the rest of the time it makes a realistic mistake
(computes the wrong value, invents a number, divides inexactly, or — the lazy
case — just writes the target as a bare literal). That keeps the task in the
middle-difficulty band where the verifier actually filters something.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path

from env import CountdownEnv, verify
from env.countdown import Task, _combine, solve

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "dataset"


# --- the noisy "model" --------------------------------------------------------

def random_solution(task: Task, rng: random.Random) -> str | None:
    """Find a *valid* expression for the target via randomized reduction.

    Repeatedly combines two random partial values; returns the first expression
    that hits the target. Produces varied correct answers across calls (unlike
    the deterministic solver), so kept data is not all identical.
    """
    for _ in range(400):
        lst = [[n, str(n)] for n in task.numbers]
        while len(lst) > 1:
            i, j = rng.sample(range(len(lst)), 2)
            va, ea = lst[i]
            vb, eb = lst[j]
            # keep only positive intermediates so a "correct" answer stays legal
            combos = [c for c in _combine(va, ea, vb, eb) if c[0] > 0]
            if not combos:
                break
            value, expr = rng.choice(combos)
            for k in sorted((i, j), reverse=True):
                lst.pop(k)
            lst.append([value, expr])
            if value == task.target:
                return expr
    return None


def _wrong_value(task: Task, rng: random.Random) -> str | None:
    """A correct-looking expression that reaches the *wrong* number."""
    other = Task(task.seed, task.numbers, task.target)
    for _ in range(40):
        decoy = task.target + rng.choice([-2, -1, 1, 2, 3])
        if decoy <= 0:
            continue
        expr = random_solution(Task(task.seed, task.numbers, decoy), rng)
        if expr:
            return expr
    return None


def _invent_number(task: Task, rng: random.Random) -> str:
    """Correct skeleton but with a number that was never provided."""
    base = random_solution(task, rng) or solve(task)
    bogus = max(task.numbers) + rng.randint(1, 5)
    return f"({base} + {bogus} - {bogus})"


def _inexact_division(task: Task, rng: random.Random) -> str | None:
    """Divide two available numbers that do not divide evenly."""
    nums = list(task.numbers)
    rng.shuffle(nums)
    for a in nums:
        for b in nums:
            if a != b and b != 0 and a % b != 0:
                return f"{a} / {b}"
    return None


def _lazy_literal(task: Task, rng: random.Random) -> str:
    """The lazy cheat: ignore the numbers, just write the target."""
    return str(task.target)


MISTAKES = [
    ("wrong_value", _wrong_value),
    ("invent_number", _invent_number),
    ("inexact_division", _inexact_division),
    ("lazy_literal", _lazy_literal),
]


def noisy_model(task: Task, rng: random.Random, p_correct: float) -> tuple[str, str]:
    """Return (mode, expression). ``mode`` labels what the model attempted."""
    if rng.random() < p_correct:
        expr = random_solution(task, rng) or solve(task)
        return "correct", expr
    # pick a mistake; fall back to a guaranteed-failing one if it can't build
    for _ in range(len(MISTAKES)):
        mode, fn = rng.choice(MISTAKES)
        expr = fn(task, rng)
        if expr is not None:
            return mode, expr
    return "lazy_literal", str(task.target)


# --- the generation + filtering loop ------------------------------------------

def reason_bucket(reason: str) -> str:
    """Collapse a verifier reason into a short category for the histogram."""
    if "not in the allowed list" in reason:
        return "used_unavailable_number"
    if "used" in reason and "available" in reason:
        return "reused_number"
    if "not exact" in reason:
        return "inexact_division"
    if "not target" in reason:
        return "wrong_value"
    if "positive integer" in reason:
        return "non_positive_intermediate"
    if "not allowed" in reason or "literal" in reason:
        return "illegal_syntax"
    return "other"


def run(tasks: int, candidates: int, p_correct: float, seed: int) -> dict:
    OUT_DIR.mkdir(exist_ok=True)
    rng = random.Random(seed)
    env = CountdownEnv()

    kept: list[dict] = []
    seen_keys: set[tuple[int, str]] = set()
    rejected_samples: list[dict] = []
    reason_counts: Counter[str] = Counter()
    mode_counts: Counter[str] = Counter()
    passed = failed = 0

    for t in range(tasks):
        task = env.reset(seed * 100_003 + t)  # distinct, deterministic seeds
        for _ in range(candidates):
            mode, expr = noisy_model(task, rng, p_correct)
            mode_counts[mode] += 1
            result = verify(task, expr)
            if result.ok:
                passed += 1
                key = (task.seed, " ".join(expr.split()))
                if key in seen_keys:
                    continue  # dedup identical (task, expression) pairs
                seen_keys.add(key)
                kept.append({
                    "seed": task.seed,
                    "numbers": list(task.numbers),
                    "target": task.target,
                    "expression": expr,
                    "value": result.value,
                })
            else:
                failed += 1
                reason_counts[reason_bucket(result.reason)] += 1
                if len(rejected_samples) < 40:
                    rejected_samples.append({
                        "seed": task.seed,
                        "numbers": list(task.numbers),
                        "target": task.target,
                        "expression": expr,
                        "mode": mode,
                        "reason": result.reason,
                    })

    _write_jsonl(OUT_DIR / "kept.jsonl", kept)
    _write_jsonl(OUT_DIR / "rejected_samples.jsonl", rejected_samples)

    total = passed + failed
    stats = {
        "config": {
            "tasks": tasks,
            "candidates_per_task": candidates,
            "p_correct": p_correct,
            "seed": seed,
        },
        "totals": {
            "candidates_generated": total,
            "passed": passed,
            "failed": failed,
            "kept_unique": len(kept),
            "pass_rate": round(passed / total, 4) if total else 0.0,
        },
        "rejection_reasons": dict(sorted(reason_counts.items())),
        "model_modes": dict(sorted(mode_counts.items())),
    }
    (OUT_DIR / "stats.json").write_text(
        json.dumps(stats, indent=2, ensure_ascii=False) + "\n")
    return stats


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tasks", type=int, default=300)
    ap.add_argument("--candidates", type=int, default=4)
    ap.add_argument("--p-correct", type=float, default=0.6)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    stats = run(args.tasks, args.candidates, args.p_correct, args.seed)
    print(json.dumps(stats, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
