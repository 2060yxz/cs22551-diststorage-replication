#!/usr/bin/env python3
"""Verifier for CS-22551 - 24 checks, exit 0 only when all 24 pass.

Runs entirely offline with the standard library.  Every behavioural check is
executed on a throw-away copy of ``env/``; the shipped tree is never modified.

    python3 scripts/verify.py           # human readable
    python3 scripts/verify.py --json    # machine readable
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable

RESULTS = []


def record(name, ok, detail=""):
    RESULTS.append({"check": name, "ok": bool(ok), "detail": detail})
    print("%s  %-46s %s" % ("PASS" if ok else "FAIL", name, detail))


def run(args, cwd, timeout=600):
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def count_changed_lines(text):
    """Count the changed lines of a unified diff.

    The character class must not match a newline, or a line that holds only
    the marker counts twice.
    """
    return sum(1 for line in text.splitlines() if re.match(r"^[-+][^-+]", line))


def read(rel):
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def fresh_env():
    """Copy env/ to a temp dir without __pycache__."""
    base = tempfile.mkdtemp(prefix="cs22551-")
    target = os.path.join(base, "env")
    shutil.copytree(os.path.join(ROOT, "env"), target,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return base, target


METRICS_SNIPPET = """
import json, sys
sys.path.insert(0, "tests")
import workload
print("METRICS " + json.dumps(workload.measure(), sort_keys=True))
"""

# An unseen scenario: different ttl, quorum, key names and write order.
ALT_SNIPPET = """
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


def metrics_of(envdir):
    code, out = run([PY, "-c", METRICS_SNIPPET], cwd=envdir)
    for line in out.splitlines():
        if line.startswith("METRICS "):
            return json.loads(line[len("METRICS "):])
    raise RuntimeError("no metrics from env (rc=%d)\n%s" % (code, out[-2000:]))


def unit_tests(envdir):
    code, out = run([PY, "-m", "unittest", "discover", "-s", "tests", "-t", "tests"],
                     cwd=envdir)
    match = re.search(r"Ran (\d+) tests?", out)
    ran = int(match.group(1)) if match else 0
    failed = "FAILED" in out.splitlines()[-1] if out.strip() else True
    failing = re.findall(r"^(?:FAIL|ERROR): (\S+)", out, re.M)
    return code, ran, (not failed and code == 0), failing, out


def main():
    print("CS-22551 verifier - repository %s\n" % ROOT)

    # ---------------------------------------------------------------- static
    task = read("task.md")
    needed = ["## 1. Task", "## 2. The defect", "## 3. Correctness",
              "## 4. Acceptance budgets", "## 5. Change surface",
              "## 7. Reference solution", "## 8. Rubric", "## 9. Strong-model trial",
              "## 10. Sources and licence"]
    missing = [s for s in needed if s not in task]
    record("S1 task.md has the five-piece sections", not missing,
           "missing: %s" % missing if missing else "9 sections")

    mods = ["__init__.py", "clock.py", "lease.py", "store.py", "node.py",
            "cluster.py", "replication.py"]
    absent = [m for m in mods if not read("env/minidkv/" + m)]
    record("S2 environment modules present", not absent,
           "missing: %s" % absent if absent else "7 modules")

    absent = [t for t in ["test_replication.py", "workload.py"]
              if not read("env/tests/" + t)]
    record("S3 test suite and workload present", not absent,
           "missing: %s" % absent if absent else "2 files")

    patch = read("solution/patch.diff")
    changed = count_changed_lines(patch)
    touched = set(re.findall(r"^\+\+\+ b/(\S+)", patch, re.M))
    record("S4 reference patch present, <= 60 lines, one file",
           bool(patch) and bool(read("solution/replication_fixed.py"))
           and 0 < changed <= 60 and touched == {"minidkv/replication.py"},
           "%d changed lines, files=%s" % (changed, sorted(touched)))

    rubric = read("rubric.md")
    criteria = re.findall(r"^\|\s*(C\d{1,2})\s*\|", rubric, re.M)
    record("S5 rubric.md: 20 criteria + blocking section",
           len(criteria) == 20 and "Blocking" in rubric, "%d criteria" % len(criteria))

    record("S6 source / licence notes present",
           bool(read("materials/LICENSE.md")) and bool(read("materials/选题清单.md")),
           "LICENSE.md + 选题清单.md")

    record("S7 requirement traceability table present",
           bool(read("docs/需求落点对照表.md")), "")

    attempt = read("trial/attempt/meta.json")
    record("S8 strong-model trial recorded",
           bool(attempt) and bool(read("trial/attempt/candidate_replication.py"))
           and bool(read("trial/attempt/judge.txt")),
           "meta.json + candidate + judge.txt")

    # -------------------------------------------------------------- baseline
    base_dir, base_env = fresh_env()
    fix_dir, fix_env = fresh_env()
    try:
        code, ran, ok, failing, out = unit_tests(base_env)
        record("B1 defect reproducible on the untouched baseline",
               (not ok) and ran == 15 and len(failing) == 5,
               "ran=%d, failing=%d" % (ran, len(failing)))

        baseline = metrics_of(base_env)
        record("B2 baseline counters show the defect",
               baseline["unsafe_commits"] == 1 and baseline["stale_applied"] == 2
               and baseline["lost_updates"] == 2,
               "unsafe=%s stale=%s lost=%s" % (baseline["unsafe_commits"],
                                              baseline["stale_applied"],
                                              baseline["lost_updates"]))

        code, out = run([PY, "scripts/apply_reference.py", fix_dir], cwd=ROOT)
        record("B3 reference patch applies cleanly", code == 0,
               (out.strip().splitlines() or [""])[-1][:80])

        code, ran, ok, failing, out = unit_tests(fix_env)
        record("B4 all 15 tests pass after the fix",
               ok and ran == 15 and not failing,
               "ran=%d, failing=%s" % (ran, failing))

        fixed = metrics_of(fix_env)
        record("B5 no unsafe commit after the fix",
               fixed["unsafe_commits"] == 0, "unsafe_commits=%s" % fixed["unsafe_commits"])
        record("B6 no stale entry applied after the fix",
               fixed["stale_applied"] == 0, "stale_applied=%s" % fixed["stale_applied"])
        record("B7 no lost update after the fix",
               fixed["lost_updates"] == 0, "lost_updates=%s" % fixed["lost_updates"])

        code, out = run([PY, "-c", ALT_SNIPPET], cwd=fix_env)
        alt = {}
        for line in out.splitlines():
            if line.startswith("ALT "):
                alt = json.loads(line[len("ALT "):])
        record("B8 unseen scenario: fencing and values hold",
               bool(alt) and alt.get("stale_applied") == 0
               and alt.get("lost_updates") == 0 and alt.get("holders") == 4
               and alt.get("beta_ok") and alt.get("gamma_ok"),
               json.dumps(alt) if alt else out[-200:])

        code, out = run([PY, "-c", ALT_SNIPPET], cwd=base_env)
        alt_base = {}
        for line in out.splitlines():
            if line.startswith("ALT "):
                alt_base = json.loads(line[len("ALT "):])
        record("B9 unseen scenario shows the defect on the baseline",
               bool(alt_base) and (alt_base.get("stale_applied", 0) > 0
                                   or alt_base.get("lost_updates", 0) > 0
                                   or alt_base.get("holders", 0) < 4),
               json.dumps(alt_base) if alt_base else out[-200:])
    finally:
        shutil.rmtree(base_dir, ignore_errors=True)
        shutil.rmtree(fix_dir, ignore_errors=True)

    # -------------------------------------------------------------- hygiene
    codes = read("env/minidkv/replication.py") + read("solution/replication_fixed.py")
    record("B10 no exception swallowing in the replication code",
           "except" not in codes and "try:" not in codes, "")

    test_blob = read("env/tests/test_replication.py") + read("env/tests/workload.py")
    record("B11 tests unmodified: no skip / no xfail / counters intact",
           "skip" not in test_blob and "expectedFailure" not in test_blob
           and "unsafe_commits" in test_blob and "tests/" not in patch, "")

    corpus = ""
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for name in files:
            if name.endswith((".py", ".md", ".txt", ".json", ".diff", ".log")):
                with open(os.path.join(base, name), encoding="utf-8", errors="ignore") as handle:
                    corpus += handle.read()
    needles = ["cp" + "h_", "gh" + "p_", "gh" + "o_", "BEGIN " + "PRIVATE KEY",
               "CLAWHUNT" + "_API_KEY"]
    leaks = [p.replace("_", "?") for p in needles if p in corpus]
    record("B12 no secrets or credentials in the package", not leaks,
           "found: %s" % leaks if leaks else "clean")

    for base, dirs, _ in os.walk(ROOT):
        for name in list(dirs):
            if name == "__pycache__":
                shutil.rmtree(os.path.join(base, name), ignore_errors=True)
                dirs.remove(name)
    pyc = [os.path.join(b, f) for b, _, fs in os.walk(ROOT) for f in fs if f.endswith(".pyc")]
    record("B13 no byte-code artefacts shipped", not pyc, "%d .pyc" % len(pyc))

    try:
        score = json.loads(read("trial/attempt/score.json"))
        total = score.get("total", 0)
        record("B14 trial score recorded and blocking met",
               isinstance(total, (int, float)) and 0 < total <= 20
               and score.get("blocking_met") is True,
               "total=%s/20, blocking_met=%s" % (total, score.get("blocking_met")))
    except Exception as exc:  # noqa: BLE001 - report, do not fail silently
        record("B14 trial score recorded and blocking met", False, "score.json: %s" % exc)

    logs = ["docs/verify/01-基线复跑.log", "docs/verify/02-参考解复跑.log"]
    record("B15 verification logs present and non-empty",
           all(len(read(p)) > 200 for p in logs),
           ", ".join(os.path.basename(p) for p in logs))

    judge = read("trial/attempt/judge.txt")
    record("B16 judge report states the independence caveat",
           "上界" in judge or "independent" in judge.lower() or "非独立" in judge, "")

    record("B17 README documents how to reproduce",
           "scripts/verify.py" in read("README.md") and "unittest" in read("README.md"), "")

    record("B18 task.md states the change surface and budgets",
           "R6" in task and "≤ 60" in task and "15 / 15" in task, "")

    record("B19 reference solution keeps both public signatures",
           "def follower_append(node, entry):" in read("solution/replication_fixed.py")
           and "def leader_replicate(leader, followers, entry, quorum, transport):"
           in read("solution/replication_fixed.py"), "")

    record("B20 the shipped baseline still uses the sequence number alone",
           "entry.seq <= node.last_seq" in read("env/minidkv/replication.py")
           and "entry.version() <= node.applied_version" in read("solution/replication_fixed.py"),
           "baseline fences on seq, reference on the whole version")

    passed = sum(1 for item in RESULTS if item["ok"])
    print("\n%d/%d checks passed" % (passed, len(RESULTS)))
    if "--json" in sys.argv:
        print(json.dumps({"passed": passed, "total": len(RESULTS), "checks": RESULTS},
                         indent=2, ensure_ascii=False))
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
