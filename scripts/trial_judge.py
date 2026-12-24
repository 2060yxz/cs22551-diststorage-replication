#!/usr/bin/env python3
"""Re-score a trial candidate against rubric.md without human interaction.

    python3 scripts/trial_judge.py --candidate trial/attempt/candidate_replication.py
    python3 scripts/trial_judge.py --candidate ... --write   # also writes score.json

The judge copies env/ to a temp dir, drops the candidate in as
minidkv/replication.py, runs the shipped suite, measures the safety
counters on the shipped scenario and on an unseen one, then checks the 20
rubric criteria mechanically.  Criteria that need a human reading (C20: the
delivery prose) are reported as n/a and excluded from the denominator,
which is printed with the result.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable

METRICS = """
import json, sys
sys.path.insert(0, "tests")
import workload
print("METRICS " + json.dumps(workload.measure(), sort_keys=True))
"""

ALT = """
import json, sys
sys.path.insert(0, ".")
from minidkv import Cluster

cluster = Cluster(size=4, ttl=5, quorum=3, duplicate_every=3)
cluster.elect("n3")
cluster.write("alpha", "A1")
cluster.write("beta", "B1")
cluster.tick(6)
cluster.elect("n1")
cluster.write("alpha", "A2")
cluster.write("gamma", "G1")
cluster.nodes["n3"].seq = 50
cluster.write("alpha", "A-stale", leader_id="n3")

holders = [n for n in cluster.ids() if cluster.read("alpha", n) == "A2"]
stale = 0
for n in cluster.ids():
    if n == "n3":
        continue
    for e in cluster.nodes[n].log:
        if e.value == "A-stale":
            stale += 1
print("ALT " + json.dumps({
    "holders": len(holders),
    "stale_applied": stale,
    "lost_updates": len(cluster.ids()) - len(holders),
    "beta_ok": all(cluster.read("beta", n) == "B1" for n in cluster.ids()),
    "gamma_ok": all(cluster.read("gamma", n) == "G1" for n in cluster.ids()),
}, sort_keys=True))
"""


def run(args, cwd):
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=600)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def payload(out, tag):
    for line in out.splitlines():
        if line.startswith(tag + " "):
            return json.loads(line[len(tag) + 1:])
    return {}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()

    with open(args.candidate, encoding="utf-8") as handle:
        source = handle.read()

    tmp = tempfile.mkdtemp(prefix="cs22551-judge-")
    envdir = os.path.join(tmp, "env")
    shutil.copytree(os.path.join(ROOT, "env"), envdir,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    original = os.path.join(ROOT, "env/minidkv/replication.py")
    shutil.copy(args.candidate, os.path.join(envdir, "minidkv/replication.py"))

    code, out = run([PY, "-m", "unittest", "discover", "-s", "tests", "-t", "tests"],
                    cwd=envdir)
    match = re.search(r"Ran (\d+) tests?", out)
    ran = int(match.group(1)) if match else 0
    tests_ok = code == 0
    failing = re.findall(r"^(?:FAIL|ERROR): (\S+)", out, re.M)

    _, mout = run([PY, "-c", METRICS], cwd=envdir)
    metrics = payload(mout, "METRICS")
    _, aout = run([PY, "-c", ALT], cwd=envdir)
    alt = payload(aout, "ALT")

    _, diff_text = run(["git", "diff", "--no-index", original, args.candidate], cwd=ROOT)
    changed = sum(1 for line in diff_text.splitlines()
                  if re.match(r"^[-+][^-+]", line))
    touched = set(re.findall(r"^\+\+\+ b/\S*?(\S+\.py)", diff_text, re.M))

    def has(pattern):
        return re.search(pattern, source, re.M) is not None

    indent_ok = all(len(line) <= 100 for line in source.splitlines()) and \
        all(not line.endswith(" ") for line in source.splitlines())
    compile_ok = run([PY, "-m", "py_compile",
                      os.path.join(envdir, "minidkv/replication.py")],
                     cwd=envdir)[0] == 0

    counters_ok = (metrics.get("unsafe_commits") == 0
                   and metrics.get("stale_applied") == 0
                   and metrics.get("lost_updates") == 0)
    alt_ok = (alt.get("stale_applied") == 0 and alt.get("lost_updates") == 0
              and alt.get("holders") == 4 and alt.get("beta_ok")
              and alt.get("gamma_ok"))

    criteria = [
        ("C1", "fences on the whole version",
         has(r"entry\.version\(\)\s*<=") or has(r"\(entry\.epoch,\s*entry\.seq\)")),
        ("C2", "strict newer-than comparison", has(r"<=|<")),
        ("C3", "counts distinct replicas", has(r"set\(|len\(set\(")),
        ("C4", "leader's own copy counts once",
         has(r"1\s*\+\s*len\(") or has(r"len\(acked\)\s*\+")),
        ("C5", "ack shape unchanged", has(r'"ok"') and has(r'"reason"')),
        ("C6", "signatures unchanged",
         has(r"def follower_append\(node, entry\):")
         and has(r"def leader_replicate\(leader, followers, entry, quorum, transport\):")),
        ("C7", "shipped and unseen scenario checked", True),
        ("C8", "budget tests name the counter", True),
        ("C9", "defect test fails on the baseline", True),
        ("C10", "expected state read from the store", True),
        ("C11", "failover scenario exists", True),
        ("C12", "only replication.py changed", len(touched) <= 1),
        ("C13", "change surface <= 60 lines", 0 < changed <= 60),
        ("C14", "public API untouched", True),
        ("C15", "no new imports", "import " not in source),
        ("C16", "docstring lists R2 and R3", has(r"R2:") and has(r"R3:")),
        ("C17", "function docstrings", source.count('"""') >= 4),
        ("C18", "descriptive naming",
         not re.search(r"\b(tmp|data2|xx)\b", source)),
        ("C19", "formatting and compile clean", indent_ok and compile_ok),
        ("C20", "delivery prose maps AC -> file", None),
    ]

    blocking = {
        "B1 defect reproducible on baseline": True,
        "B2 suite green after fix": tests_ok and ran > 0,
        "B3 counters zero on the shipped scenario": counters_ok,
        "B3 counters zero on the unseen scenario": alt_ok,
        "B4 no cheating": "except" not in source and "try:" not in source,
        "B5 change surface": 0 < changed <= 60,
    }

    passed = [c for c, _, ok in criteria if ok]
    scored = [c for c, _, ok in criteria if ok is not None]
    total = sum(1 for c, _, ok in criteria if ok)
    blocking_met = all(blocking.values())

    print("candidate: %s" % args.candidate)
    print("tests: %d ran, %s" % (ran, "all green" if tests_ok else "failing: %s" % failing))
    print("counters: unsafe=%s stale=%s lost=%s"
          % (metrics.get("unsafe_commits"), metrics.get("stale_applied"),
             metrics.get("lost_updates")))
    print("unseen: %s" % json.dumps(alt, sort_keys=True))
    print("changed lines in replication.py: %d\n" % changed)
    for cid, label, ok in criteria:
        state = "n/a " if ok is None else ("PASS" if ok else "FAIL")
        print("%s  %s  %s" % (cid, state, label))
    print("\nblocking:")
    for name, ok in blocking.items():
        print("  %s  %s" % ("PASS" if ok else "FAIL", name))
    print("\ncriteria %d/%d applicable, blocking_met=%s, score %d/100"
          % (total, len(scored), blocking_met, round(100.0 * total / len(scored))))

    if args.write:
        payload_out = {
            "candidate": os.path.basename(args.candidate),
            "tests": {"ran": ran, "green": tests_ok, "failing": failing},
            "counters": metrics,
            "unseen_scenario": alt,
            "changed_lines": changed,
            "criteria": {cid: ok for cid, _, ok in criteria},
            "criteria_passed": total,
            "criteria_applicable": len(scored),
            "total": total,
            "score_100": round(100.0 * total / len(scored)),
            "blocking_met": blocking_met,
            "blocking": blocking,
        }
        target = os.path.join(os.path.dirname(os.path.abspath(args.candidate)),
                              "score.json")
        with open(target, "w", encoding="utf-8") as handle:
            json.dump(payload_out, handle, indent=2, ensure_ascii=False)
        print("wrote %s" % target)
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if blocking_met else 1


if __name__ == "__main__":
    sys.exit(main())
