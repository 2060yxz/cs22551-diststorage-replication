# CS-22551 — Replicated key-value store: quorum counting and version fencing (Bug Fixing)

**Domain:** distributed storage · **Type:** bug fixing · **Level:** expert
**Environment:** Python 3.10+ standard library only, single machine, no external services.

---

## 1. Task (what the buyer gets)

`minidkv` is a small but real replicated key-value store: a lease-based
leader, followers that apply entries to a log and a versioned state, a
quorum rule for commits, and a transport that is at-least-once.

The engine **works** in the happy path — 10 of its 15 tests pass on the
shipped baseline — but it breaks in exactly the place that matters in
production: **after a failover**. Two independent safety bugs in the
replication path let a deposed leader overwrite the current leader's write,
and let a duplicated acknowledgement fake a quorum.

The job is to fix the replication path **without touching anything else**.

Deliverable of the task taker: an edited `env/minidkv/replication.py` that

* satisfies every budget in section 4, and
* keeps every correctness guarantee in section 3 intact.

The buyer receives this five-piece package (task / environment / reference
solution / rubric + blocking criteria / strong-model trial) plus source and
licence notes.

## 2. The defect

The whole defect lives in `env/minidkv/replication.py` (two functions,
31 lines of code in total). Both defects are invisible in the happy path
and only show up once a leader changes or the transport duplicates a message.

### D1 — the follower fences on the sequence number alone

```python
def follower_append(node, entry):
    if entry.seq <= node.last_seq:
        return {"ok": False, "reason": "stale", ...}
    node.apply_entry(entry)
    ...
```

An entry's version is the pair `(epoch, seq)`: `epoch` is the leader term
that produced it, `seq` is its position inside that term. **Sequence numbers
restart at 1 in every new term.** The shipped code compares `entry.seq` with
`node.last_seq` and ignores the term entirely, so:

* a follower that already applied `seq=7` of term 1 refuses the first write
  of term 2 (`seq=1`) as "stale" — the new leader's writes never reach it;
* conversely, an entry of a deposed term with a high sequence number is
  accepted and overwrites the current leader's value.

Both directions were measured on the shipped baseline (`env/tests/workload.py`):

| Counter | Baseline | Required |
|---|---|---|
| `stale_applied` (entries of an old term a follower applied) | **2** | 0 |
| `lost_updates` (replicas not showing the acknowledged value) | **2** | 0 |

### D2 — the leader counts acknowledgements, not replicas

```python
for follower in followers:
    for reply in transport(follower, entry):
        if reply.get("ok"):
            acks += 1
            replicas.append(follower.id)
```

The transport is at-least-once: the same acknowledgement can reach the
leader more than once (a retrying client over a duplicating network). The
shipped code adds one to `acks` per acknowledgement received, so a quorum
of three can be reached with **one** follower that answered twice:

| Counter | Baseline | Required |
|---|---|---|
| `unsafe_commits` (write reported committed while fewer than the quorum hold it) | **1** | 0 |

The correct rule: a write is committed when a quorum of **distinct
replicas** hold it. The leader itself counts as one of them (it holds its
own entry).

Reproduce (60 seconds):

```bash
cd env && python3 -m unittest discover -s tests -t tests -v   # 15 tests, 5 failures
python3 tests/workload.py                                     # unsafe_commits 1, stale_applied 2, lost_updates 2
```

## 3. Correctness guarantees that must survive the change

1. `put` / `get` semantics: the newest version of a key is the visible one;
   a key that was never written reads as `None`.
2. `Store.apply` keeps the visible value of a key and its version in step:
   an older version never replaces a newer one.
3. The leader always holds its own write, even when the transport drops
   every follower message.
4. A write is reported committed only when the quorum of **distinct**
   replicas holds it — the leader's own copy counts once.
5. `Entry.version()` is `(epoch, seq)` and stays the comparable version of an
   entry.
6. The public API (`Clock`, `LeaseTable`, `LeaseHeld`, `Node`, `Entry`,
   `Store`, `Cluster`, `Cluster.write`, `Cluster.read`, `Node.read`,
   `Node.version_of`, `Node.keys`, `leader_append`, `leader_replicate`) is
   frozen: names, signatures and return shapes stay as shipped.
7. `env/minidkv/clock.py`, `env/minidkv/lease.py`, `env/minidkv/store.py`,
   `env/minidkv/node.py`, `env/minidkv/cluster.py` and both test files are
   read-only.

## 4. Acceptance budgets

| Metric | Budget | Baseline |
|---|---|---|
| `unsafe_commits` on the shipped scenario | **0** | 1 |
| `stale_applied` on the shipped scenario | **0** | 2 |
| `lost_updates` on the shipped scenario | **0** | 2 |
| shipped test suite | **15 / 15** | 10 / 15 |
| the same three counters on an unseen scenario (different ttl, quorum, key names and write order) | **0 / 0 / 0** | — |
| changed lines in `env/minidkv/replication.py` | **≤ 60** | — |

A "fix" that reaches the numbers by suppressing the counters, by swallowing
the stale entries, by not counting acks at all, or by editing the test files
fails section 3 and the blocking criteria.

## 5. Change surface (rules R1–R6)

| Rule | Requirement |
|---|---|
| R1 | Only `env/minidkv/replication.py` may be modified. Everything else under `env/` is read-only. |
| R2 | `follower_append` must fence on the **whole version** `(epoch, seq)`, not on the sequence number alone. |
| R3 | `leader_replicate` must count **distinct replicas**, not acknowledgements. |
| R4 | The change is at most **60 changed lines** in that one file. |
| R5 | No new module, no new dependency, standard library only. The import block of `replication.py` stays as shipped. |
| R6 | The two functions keep their names, their arguments and their return shapes (`{"ok", "reason", "epoch", "seq"}` and `{"committed", "acks", "replicas"}`). |

## 6. Environment layout

```
env/minidkv/__init__.py      public API re-exports
env/minidkv/clock.py         logical clock (read-only)
env/minidkv/lease.py         lease table, epochs (read-only)
env/minidkv/store.py         versioned key-value state (read-only)
env/minidkv/node.py          replica: log, applied version, state (read-only)
env/minidkv/cluster.py       cluster, transport, write path (read-only)
env/minidkv/replication.py   THE FILE TO FIX
env/tests/test_replication.py  15 tests (read-only)
env/tests/workload.py          safety counters (read-only)
```

The transport delivers every request and may deliver the same
acknowledgement twice (`duplicate_every=2` by default) and may drop
requests (`drop_after`). Nothing sleeps: the cluster has a logical clock and
the tests advance it by hand.

## 7. Reference solution

`solution/replication_fixed.py` replaces `env/minidkv/replication.py`. The
patch changes **20 lines** (7 of them code, the rest the module docstring):

* `follower_append` compares `entry.version()` with `node.applied_version`
  instead of `entry.seq` with `node.last_seq` (1 code line);
* `leader_replicate` collects the acknowledged follower ids in a set and
  commits on `1 + len(acked) >= quorum` (6 code lines).

`solution/patch.diff` is the diff that applies the reference solution to the
shipped tree. It is what `scripts/verify.py` uses to check the budgets, and
`scripts/run_tests.py --fixed` applies it to a throw-away copy of `env/`.

## 8. Rubric

`rubric.md` holds 20 criteria (C1–C20) over code quality, test quality,
change scope and conventions, plus the blocking criteria B1–B5 that must
all hold for any score. `scripts/verify.py` turns the mechanical part of the
rubric into 24 executable checks.

## 9. Strong-model trial

`trial/attempt/` holds a full attempt of a strong model on this task: the
prompt it was given (`prompt.md`), its output verbatim
(`candidate_replication.py`, `raw_output.txt`), the mechanical re-scoring
(`score.json`) and the judge report (`judge.txt`, `meta.json`). The judge
script `scripts/trial_judge.py` re-scores any candidate without a human in
the loop.

## 10. Sources and licence

`materials/LICENSE.md` declares every item of the package original, lists the
third-party material (none: standard library only) and the licence under
which the buyer may use, modify and redistribute it — including use as
training and evaluation data for AI models. `materials/选题清单.md` records
which item of the collection this is and how it differs from the sibling
items (a compiler escape-analysis bug and an LSM write-amplification
regression): this one is a **correctness** defect in a **replicated** store,
fenced by a **term** and a **quorum**, not a single-node cost model.
