# CS-22551 — Replicated key-value store: quorum counting and version fencing

A Harbor-style task item: a complete, runnable coding task with its
environment, reference solution, rubric, blocking criteria and a strong-model
trial.

**Domain** distributed storage · **Type** bug fixing · **Level** expert
**Language** Python 3.10+, standard library only, offline, no services.

## The defect in one paragraph

`minidkv` is a small replicated key-value store with a lease-based leader,
followers that apply entries to a log and a versioned state, a quorum rule
for commits, and an at-least-once transport. It works in the happy path
(10 of its 15 tests pass as shipped) and breaks in exactly the place that
matters in production: **after a failover**. Two independent safety bugs in
`env/minidkv/replication.py` let a deposed leader overwrite the current
leader's write, and let a duplicated acknowledgement fake a quorum. The
taker changes **one file** and must keep every counter at zero.

## Layout

```
task.md                     the task statement (10 sections)
rubric.md                   20 criteria C1–C20 + blocking criteria B1–B5
env/minidkv/                the environment (7 modules; replication.py is the file to fix)
env/tests/                  15 tests + the safety scenario (read-only)
solution/                   reference solution (replication_fixed.py) and its patch
scripts/                    run_tests.py, apply_reference.py, verify.py, trial_judge.py
trial/attempt/              strong-model attempt, mechanical scoring, judge report
materials/                  sources, originality and licence; collection index
docs/                       requirement-to-file table, verification logs
```

## How to reproduce

```bash
# the defect, on the untouched baseline
cd env && python3 -m unittest discover -s tests -t tests -v   # 15 tests, 5 failures
python3 tests/workload.py                                     # unsafe 1, stale 2, lost 2
cd ..

# the reference fix, applied to a throw-away copy of env/
python3 scripts/run_tests.py --fixed                           # 15 tests, OK
python3 scripts/verify.py                                     # 24/24 checks passed

# the strong-model trial, re-scored from scratch
python3 scripts/trial_judge.py --candidate trial/attempt/candidate_replication.py
```

Nothing is installed and nothing is downloaded: the whole package runs on
the Python standard library. `scripts/verify.py` never modifies the shipped
tree — it works on throw-away copies under the system temporary directory.

## What the verifier checks

24 checks in three groups:

* **S1–S8** — the package is complete: the five-piece task statement, the
  seven environment modules, both test files, the reference patch (≤ 60
  lines, one file), the 20 criteria, the licence notes, the requirement
  table and the trial record.
* **B1–B9** — the behaviour: the defect reproduces on the untouched
  baseline (exactly 5 failures, `unsafe_commits` 1, `stale_applied` 2,
  `lost_updates` 2), the reference patch applies cleanly, all 15 tests pass
  after it, all three counters are 0 on the shipped scenario **and** on an
  unseen one (different ttl, quorum, size, key names and write order), and
  the unseen scenario does show the defect on the baseline.
* **B10–B20** — hygiene: no exception swallowing, the tests are unmodified,
  no credentials anywhere in the tree, no byte-code artefacts, the trial
  score is recorded with the blocking criteria met, both verification logs
  are present, the judge report states its independence caveat, the README
  documents the reproduction, and the reference solution keeps both public
  signatures.

## Licence

Original work, standard library only. See `materials/LICENSE.md` for the
originality statement, the third-party list, the data and compliance notes
and the permitted uses (training, evaluation, modification, redistribution).
