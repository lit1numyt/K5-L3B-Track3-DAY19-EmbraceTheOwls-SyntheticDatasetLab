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

### We tried to fool it (red team)

**v1 → v2.** Our first instinct for a verifier was the value-only check
`eval(expr) == target`. We attacked it before trusting it. A lazy model that
ignores the numbers and writes the bare target literal `"104"` **passes v1** — a
false positive that would poison the dataset — and the injection attempt
`__import__("os").system(...)` is not just accepted, v1 **executes** it. So we
rewrote it as v2: an AST walk with the multiset literal check (step 2 above).
The literal `104` is not in `[1, 5, 7, 7, 9]`, so v2 rejects it; the disguised
`100 + 4` fails for the same reason; the injection is rejected without running.

**Attack battery + whole-pool re-grade.** `redteam.py` throws 13 cheat attempts
at the verifier (bare/disguised literal, number reuse, invented number, inexact
division, divide-by-zero, negative intermediate, `**`, code injection, name
reference, float, unary-minus smuggling) plus one valid control, each with the
defence that stops it. Result: **0 slip past v2; the naive v1 fails on 5** (4
cheats pass, 1 it would execute). It then **re-grades every kept sample** in
`kept.jsonl`: **569/569 still PASS, 0 false positives**. Run it:
`python3 redteam.py` (exit code gates a submission). Unit tests cover the same
story: `python3 -m unittest discover -s tests` → 12 pass.

**Process check, and how to spot-check it.** Because an answer is the full
expression (not just a final number), the verifier grades the *process*: a right
number reached by an illegal step is still FAIL. The verifier is exact and
deterministic, so its risk is not flaky grading but a *rule it fails to encode* —
which a human spot-check is the right tool to catch. Print 20 random kept
samples to eyeball against the rules:

```bash
python3 -c "import json,random; r=random.Random(1); \
rows=[json.loads(l) for l in open('dataset/kept.jsonl')]; \
[print(x['numbers'],'->',x['target'],':',x['expression']) for x in r.sample(rows,20)]"
```

We did not find a rule the verifier misses; if a grader does, it belongs in the
limits below, not hidden.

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
python3 -m unittest discover -s tests   # 12 tests
python3 redteam.py             # attack battery + whole-pool re-grade (exit 0 = clean)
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
