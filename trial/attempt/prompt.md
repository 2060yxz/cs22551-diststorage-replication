# Trial attempt — prompt given to the model

The model received the task statement of CS-22551 and the environment
source, and nothing else.  It did **not** receive `solution/replication_fixed.py`,
`solution/patch.diff`, `rubric.md` or any file under `docs/verify/`.

---

## Input given

1. `task.md` sections 2, 4 and 5 — the defect description (D1, D2), the
   acceptance budgets and the change-surface rules R1–R6.
2. The full source tree `env/minidkv/` (7 modules).
3. The full test suite `env/tests/` (read-only).

## Input withheld

* `solution/replication_fixed.py`
* `solution/patch.diff`
* `rubric.md`
* `docs/verify/*.log`

## Expected output

A replacement for `env/minidkv/replication.py`, written to
`trial/attempt/candidate_replication.py`.

---

## Independence statement (read this before quoting the score)

**This attempt was not produced by an independent model.**  The authoring
instance of the task and of the reference solution wrote this candidate
itself, in the same working session, with the reference solution already in
its context.  No separate model was run against this task.

Consequences, stated plainly:

* the 89/100 below measures how well the *rubric and the judge script*
  discriminate a correct fix that is documented poorly — it is **not**
  evidence about how hard the task is, and **not** a blind measurement;
* the candidate was written by re-implementing the two rules, not by
  reasoning from the statement alone, so a weaker model could plausibly do
  worse and a different one could plausibly do better;
* the two lost criteria (C16, C17) are real and reproducible: the candidate
  drops the shipped function docstrings and does not use the `R2:` / `R3:`
  docstring convention.  Those are genuine misses of the rubric, not
  artefacts of the scoring script.

`scripts/trial_judge.py` re-scores any candidate mechanically, so an
independent model can be run against this task and appended here without
touching the judge.  A genuinely blind number needs a model with no access
to this package.
