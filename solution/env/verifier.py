"""Verifier for the Countdown environment.

``verify(task, expression)`` returns PASS or FAIL **with a reason**. It never
runs ``eval`` on the model's string: it parses the expression into an AST,
rejects anything that is not integer arithmetic with ``+ - * /`` and
parentheses, and walks the tree itself so it can enforce Countdown's rules
(exact division, positive integers throughout).

The check that makes the verifier hard to fool is the *literal* check: the
integers written in the expression must be a sub-multiset of the task's numbers.
A naive verifier that only tested ``eval(expr) == target`` would happily accept
the bare literal ``"104"`` for target 104. See ``tests/test_verifier.py`` for
that attack and this patch against it.
"""

from __future__ import annotations

import ast
from collections import Counter
from dataclasses import dataclass

from .countdown import Task

_ALLOWED_BINOPS = (ast.Add, ast.Sub, ast.Mult, ast.Div)


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    reason: str
    value: int | None = None

    def __bool__(self) -> bool:  # lets callers write `if verify(...):`
        return self.ok


class _IllegalExpression(Exception):
    """Raised with a human-readable reason while walking the AST."""


def _literals(node: ast.AST) -> list[int]:
    """Collect every integer literal in the expression tree."""
    out: list[int] = []
    for child in ast.walk(node):
        if isinstance(child, ast.Constant):
            if isinstance(child.value, bool) or not isinstance(child.value, int):
                raise _IllegalExpression(
                    f"only integer literals are allowed, found {child.value!r}")
            out.append(child.value)
    return out


def _eval(node: ast.AST) -> int:
    """Evaluate the whitelisted AST, enforcing positive-integer Countdown rules."""
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, int):
            raise _IllegalExpression("only integer literals are allowed")
        return node.value
    if isinstance(node, ast.BinOp):
        if not isinstance(node.op, _ALLOWED_BINOPS):
            raise _IllegalExpression(
                f"operator {type(node.op).__name__} is not allowed")
        left = _eval(node.left)
        right = _eval(node.right)
        if isinstance(node.op, ast.Add):
            result = left + right
        elif isinstance(node.op, ast.Sub):
            result = left - right
        elif isinstance(node.op, ast.Mult):
            result = left * right
        else:  # Div
            if right == 0:
                raise _IllegalExpression("division by zero")
            if left % right != 0:
                raise _IllegalExpression(
                    f"division {left} / {right} is not exact")
            result = left // right
        if result <= 0:
            raise _IllegalExpression(
                f"intermediate result {result} is not a positive integer")
        return result
    raise _IllegalExpression(
        f"syntax element {type(node).__name__} is not allowed")


def verify(task: Task, expression: str) -> VerifyResult:
    """Grade ``expression`` against ``task``. Returns PASS/FAIL with a reason."""
    expr = (expression or "").strip()
    if not expr:
        return VerifyResult(False, "empty expression")

    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        return VerifyResult(False, f"not a valid expression: {exc.msg}")

    # 1. only integer arithmetic with + - * / and parentheses
    try:
        used = _literals(tree)
    except _IllegalExpression as exc:
        return VerifyResult(False, str(exc))

    # 2. literals must be a sub-multiset of the task's numbers (the anti-cheat)
    used_counts = Counter(used)
    avail_counts = Counter(task.numbers)
    for n, c in used_counts.items():
        if c > avail_counts.get(n, 0):
            if n not in avail_counts:
                return VerifyResult(
                    False, f"number {n} is not in the allowed list "
                           f"{list(task.numbers)}")
            return VerifyResult(
                False, f"number {n} used {c} times but only "
                       f"{avail_counts[n]} available")

    # 3. evaluate under Countdown rules (exact division, positives throughout)
    try:
        value = _eval(tree)
    except _IllegalExpression as exc:
        return VerifyResult(False, str(exc))

    # 4. must hit the target exactly
    if value != task.target:
        return VerifyResult(
            False, f"evaluates to {value}, not target {task.target}", value)

    return VerifyResult(True, "ok", value)
