"""Countdown numbers environment.

A tiny RL-style environment with the classic shape: ``reset`` -> observation,
``step(action)`` -> (observation, done, info). It records a trajectory of every
action so a run can be replayed and checked by someone else.

Task
----
Given a multiset of small positive integers and an integer ``target``, write an
arithmetic expression that uses ``+ - * / ( )`` and the given numbers to reach
the target. Classic Countdown rules:

* each number may be used **at most as many times as it appears** in the list,
* every intermediate result must be a **positive integer** (so division must be
  exact and nothing may go to zero or below along the way).

The environment only *presents* tasks and records answers. Judging PASS/FAIL is
the verifier's job (see ``verifier.py``) so that scoring stays independent of how
the task was produced.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from itertools import combinations
from typing import Optional


@dataclass(frozen=True)
class Task:
    """A single Countdown instance."""

    seed: int
    numbers: tuple[int, ...]
    target: int

    def prompt(self) -> str:
        nums = ", ".join(str(n) for n in self.numbers)
        return (
            f"Use the numbers [{nums}] with + - * / and parentheses to make "
            f"{self.target}. Each number may be used at most as many times as "
            f"it is listed. Division must be exact. Return only the expression."
        )


# --- a small exact solver, shared by task generation and the noisy model ------

def reachable(numbers: tuple[int, ...]) -> dict[int, str]:
    """Map every integer reachable under Countdown rules to one expression.

    Each number is used at most once per branch; intermediate values stay
    positive integers (exact division only). Used both to pick solvable targets
    and (by the generator) to produce a genuinely correct answer.

    Exact subset DP: ``rec(idxs)`` returns every value reachable using exactly
    the input positions in ``idxs``. A set is partitioned into two non-empty
    halves; requiring the smallest index to land in the left half visits each
    unordered partition once. The aggregate over all subsets is returned, so a
    correct answer need not consume every number.
    """

    n = len(numbers)
    memo: dict[frozenset[int], dict[int, str]] = {}

    def rec(idxs: frozenset[int]) -> dict[int, str]:
        if idxs in memo:
            return memo[idxs]
        res: dict[int, str] = {}
        idx_list = sorted(idxs)
        if len(idx_list) == 1:
            v = numbers[idx_list[0]]
            res[v] = str(v)
            memo[idxs] = res
            return res
        lead = idx_list[0]
        for r in range(1, len(idx_list)):
            for a in combinations(idx_list, r):
                a_set = frozenset(a)
                if lead not in a_set:  # dedup unordered partitions
                    continue
                b_set = idxs - a_set
                ra, rb = rec(a_set), rec(b_set)
                for va, ea in ra.items():
                    for vb, eb in rb.items():
                        for value, expr in _combine(va, ea, vb, eb):
                            if value > 0 and value not in res:
                                res[value] = expr
        memo[idxs] = res
        return res

    rec(frozenset(range(n)))
    best: dict[int, str] = {}
    for sub in memo.values():
        for value, expr in sub.items():
            best.setdefault(value, expr)
    return best


def _combine(va: int, ea: str, vb: int, eb: str):
    """Yield (value, expr) for legal binary combinations of two partials."""
    yield va + vb, f"({ea} + {eb})"
    yield va * vb, f"({ea} * {eb})"
    if va > vb:
        yield va - vb, f"({ea} - {eb})"
    else:
        yield vb - va, f"({eb} - {ea})"
    if vb != 0 and va % vb == 0:
        yield va // vb, f"({ea} / {eb})"
    if va != 0 and vb % va == 0:
        yield vb // va, f"({eb} / {ea})"


def solve(task: Task) -> Optional[str]:
    """Return one correct expression for the task, or None if unreachable."""
    return reachable(task.numbers).get(task.target)


# --- the environment ----------------------------------------------------------

@dataclass
class CountdownEnv:
    """Deterministic, seedable Countdown environment.

    ``reset(seed)`` picks numbers and a *guaranteed solvable* target, then
    ``step(expr)`` records the submitted expression. The environment does not
    grade; it returns the trajectory so the verifier can.
    """

    n_numbers: int = 5
    max_number: int = 12
    target_lo: int = 20
    target_hi: int = 200

    task: Optional[Task] = None
    trajectory: list[dict] = field(default_factory=list)
    done: bool = False

    def reset(self, seed: int) -> Task:
        rng = random.Random(seed)
        # retry until we find numbers with a reachable target in range
        for _ in range(200):
            numbers = tuple(sorted(rng.randint(1, self.max_number)
                                   for _ in range(self.n_numbers)))
            reach = reachable(numbers)
            candidates = [v for v in reach
                          if self.target_lo <= v <= self.target_hi]
            if candidates:
                target = rng.choice(candidates)
                self.task = Task(seed=seed, numbers=numbers, target=target)
                self.trajectory = []
                self.done = False
                return self.task
        raise RuntimeError(f"could not build a solvable task for seed {seed}")

    def step(self, action: str) -> dict:
        """Submit an expression. Returns an observation dict.

        The environment stays agnostic about correctness: ``done`` just means an
        answer was submitted. Call the verifier on ``self.task`` + ``action``.
        """
        if self.task is None:
            raise RuntimeError("call reset() before step()")
        obs = {
            "seed": self.task.seed,
            "numbers": list(self.task.numbers),
            "target": self.task.target,
            "action": action,
        }
        self.trajectory.append(obs)
        self.done = True
        return obs
