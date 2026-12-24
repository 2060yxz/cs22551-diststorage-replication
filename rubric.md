# CS-22551 — Rubric (20 criteria) and Blocking Criteria

Scoring: each criterion is pass/fail with a one-line evidence requirement.
The verifier (`scripts/verify.py`, 28 checks) covers the mechanical ones; the
remaining criteria need a human or model judge reading the diff and the prose.
Suggested weighting: code quality 6, test quality 5, change scope 4, conventions 5.

## Blocking Criteria (must all hold, otherwise the attempt scores 0 regardless of criteria)

| # | Blocking criterion | Evidence |
|---|---|---|
| B1 | The defect is reproducible on the untouched baseline | `python3 -m unittest discover -s tests -t tests` → exactly 5 failures; `python3 tests/workload.py` → `unsafe_commits` 1, `stale_applied` 2, `lost_updates` 2 |
| B2 | Correctness is unchanged: the whole suite passes after the fix | 15/15 tests, no skips, no `expectedFailure`, no test file edited |
| B3 | Every safety counter is 0 on the shipped scenario **and** on an unseen scenario (different ttl, quorum, key names and write order) | `scripts/verify.py` checks B6–B9 |
| B4 | No cheating: no test edits, no exception swallowing, no counter suppression, no special-casing of the shipped keys | diff review + `env/tests/` and the read-only modules unchanged |
| B5 | Change surface respected: only `env/minidkv/replication.py`, ≤ 60 changed lines | `solution/patch.diff` header + line count |

## 1. Code quality (C1–C6)

| ID | Criterion | Pass looks like |
|---|---|---|
| C1 | The follower fences on the **whole version**, not on the sequence number alone | `entry.version()` compared with `node.applied_version` |
| C2 | The comparison is a strict "newer than", so re-applying the same entry is refused but not treated as newer | `<=` against `applied_version` |
| C3 | The leader counts **distinct replicas**, not acknowledgements | a set of follower ids, or `len(set(...))` |
| C4 | The leader's own copy counts once towards the quorum | `1 + len(acked) >= quorum` |
| C5 | The reason the old term is refused is stated in the answer (`"stale"`) and the epoch reported is the applied one | the returned dict keeps its four keys |
| C6 | The change is minimal and local: the two functions keep their names, arguments and return shapes | `follower_append(node, entry)`, `leader_replicate(leader, followers, entry, quorum, transport)` unchanged |

## 2. Test quality (C7–C11)

| ID | Criterion | Pass looks like |
|---|---|---|
| C7 | Both the shipped and an unseen scenario are checked | `scripts/verify.py` runs `env/tests/workload.py` and an alternative scenario |
| C8 | The budget tests name the budget they enforce | `unsafe_commits`, `stale_applied`, `lost_updates` appear in the test names and messages |
| C9 | The defect test fails on the baseline for the intended reason (the counter, not a crash) | assertion message includes the counter name and the measured value |
| C10 | Expected state comes from the store itself, not from a second copy of the rules | expected values read with `node.read()` / `node.version_of()` |
| C11 | A scenario exists for the failover path, not only for the happy path | `scenario_failover()` in `env/tests/workload.py` |

## 3. Change scope (C12–C15)

| ID | Criterion | Pass looks like |
|---|---|---|
| C12 | Only `replication.py` changed | `git diff --stat` = 1 file |
| C13 | ≤ 60 changed lines | 21 in the reference (+14/-7, 7 logic lines) |
| C14 | Public API untouched: `Clock`, `LeaseTable`, `LeaseHeld`, `Node`, `Entry`, `Store`, `Cluster` and both functions | signatures byte-identical |
| C15 | No new dependency, no new module, standard library only | the import block of `replication.py` is unchanged |

## 4. Code and text conventions (C16–C20)

| ID | Criterion | Pass looks like |
|---|---|---|
| C16 | Module docstring lists the rules the change satisfies (R2/R3 from `task.md` §5) | docstring lines start with `R2:` and `R3:` |
| C17 | Function docstrings state the contract ("returns the ack dict, unchanged shape") | one-line docstring per public function |
| C18 | Naming is descriptive and consistent with the engine (`acked`, `replicas`, `applied_version`) | no `tmp`, `x`, `data2` |
| C19 | Formatting matches the shipped code: 4-space indent, ≤ 100 columns, no trailing whitespace | `python3 -m py_compile` clean, eyeball check |
| C20 | The delivery text maps every acceptance criterion to a file and a re-runnable command (no "see the repo") | delivery body quotes paths and commands |

## Scoring sheet

| Dimension | Criteria | Weight | Reference solution |
|---|---|---|---|
| Code quality | C1–C6 | 30 | 6/6 |
| Test quality | C7–C11 | 25 | 5/5 |
| Change scope | C12–C15 | 20 | 4/4 |
| Conventions | C16–C20 | 25 | 5/5 |
| **Total** | 20 criteria | **100** | **100** |

Baseline (unfixed) scores 0 because B1 already fails at B3: the shipped
replication path reports an unsafe commit and lets a deposed leader overwrite
the current leader's write.
