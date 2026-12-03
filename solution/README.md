# LAB 19 · EmbraceTheOwls — Countdown dataset

A small **environment + verifier** for the Countdown numbers puzzle, and a
**synthetic dataset** of verified solutions filtered out of a noisy generator.
Everything is Python stdlib only, free, offline and seeded, so every number
below can be recomputed.

## Task

Given a multiset of small positive integers and an integer **target**, write an
arithmetic expression using `+ − × ÷` and parentheses that reaches the target.
Countdown rules: each number is used **at most as many times as it is listed**,
and every intermediate result must be a **positive integer** (so division is
exact). Example (seed 0): numbers `[1, 5, 7, 7, 9]`, target `104`,
`(((5 + 9) * 7) + 7) - 1`.

We picked this because it sits in the **middle-difficulty band**: a model often
computes *an* answer but not always the *right*, *rule-legal* one — so the
verifier actually has something to filter.

## Environment — `env/countdown.py`

`CountdownEnv.reset(seed)` picks numbers and a **guaranteed-solvable** target
(it only offers targets a bundled exact solver can reach), returning a `Task`.
`step(expr)` records the submitted expression and the trajectory. The
environment **does not grade** — scoring is the verifier's job, kept separate so
it is independent of how an answer was produced.

## Verifier — `env/verifier.py`

`verify(task, expr) → PASS/FAIL + reason`. It **never runs `eval`**: it parses
the expression to an AST and checks, in order:

1. only integer literals and `+ − × ÷` / parentheses (rejects names, calls,
   `**`, floats → safe against injection);
2. **literals are a sub-multiset of the task's numbers** (the anti-cheat);
3. Countdown rules while evaluating the tree itself: exact division, positive
   integers throughout, no divide-by-zero;
4. value equals the target.

### We tried to fool it

**Attack:** a lazy model ignores the numbers and writes the target as a bare
literal (`"104"`). A naive verifier that only checks `eval(expr) == target`
**accepts** it — a false positive that would poison the dataset.
`tests/test_verifier.py::TestFoolTheVerifier` demonstrates the naive verifier
being fooled. **Patch:** step 2 above — the literal `104` is not in
`[1, 5, 7, 7, 9]`, so the real verifier rejects it. A disguised variant
(`100 + 4`) is rejected for the same reason. 12 tests, all passing:
`python3 -m unittest discover -s tests`.

## Dataset — `dataset/`

The generator (`generate.py`) runs a **noisy model**: it genuinely solves with
probability `p_correct`, otherwise makes a realistic mistake (wrong value,
invented number, inexact division, or the lazy literal). Every candidate goes
through the verifier; passing `(task, expression)` pairs are kept and deduped.

| Measure | Value |
|---|---|
| Tasks (seeds) | 300 |
| Candidates generated | 1200 (4 per task) |
| Passed → **kept (unique)** | 720 → **569** |
| Failed | 480 |
| Pass rate | **0.60** |

Rejections by reason: `used_unavailable_number` 234, `wrong_value` 134,
`inexact_division` 112. Full breakdown in `dataset/stats.json`; 40 labelled
rejected examples in `dataset/rejected_samples.jsonl`.

**Reproduce (byte-identical):**

```bash
cd solution
python3 generate.py            # defaults: --tasks 300 --candidates 4 --p-correct 0.6 --seed 7
python3 -m unittest discover -s tests
```

## Limits / what's missing (honest)

- **The "model" is a scripted noisy solver, not a real LLM.** The pass rate is a
  dialled parameter (`p_correct`), not a measured property of any model. It
  proves the *pipeline* filters correctly; it does **not** measure model skill.
- **Mistake modes are hand-written**, so the rejected distribution reflects our
  four modes, not the natural error distribution of a real model.
- **Kept solutions are verifier-correct, not diverse or minimal** — no check for
  distinct strategies, and easy targets are over-represented since `reset` only
  offers solvable ones.
- The verifier assumes **integer-only** Countdown; it does not accept unary minus
  or decimals by design.

## AI assistance

Built with the help of Claude Code (Claude Opus 4.8) for scaffolding, the
AST verifier and the generator; all design choices, the fool-the-verifier case
and the numbers were reviewed and re-run by the team.
