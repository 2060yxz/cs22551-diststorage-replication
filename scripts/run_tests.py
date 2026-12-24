#!/usr/bin/env python3
"""Run the shipped test suite of the env tree.

    python3 scripts/run_tests.py            # baseline (expect 5 failures)
    python3 scripts/run_tests.py --fixed    # apply the reference solution
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    fixed = "--fixed" in sys.argv
    workdir = tempfile.mkdtemp(prefix="cs22551-run-")
    envdir = os.path.join(workdir, "env")
    shutil.copytree(os.path.join(ROOT, "env"), envdir,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    try:
        if fixed:
            code = subprocess.call([sys.executable, "scripts/apply_reference.py"],
                                   cwd=ROOT)
            if code:
                print("reference solution could not be applied")
                return code
            shutil.copy(os.path.join(ROOT, "solution/replication_fixed.py"),
                        os.path.join(envdir, "minidkv/replication.py"))
            print("== mode: reference solution applied ==")
        else:
            print("== mode: shipped baseline ==")
        code = subprocess.call([sys.executable, "-m", "unittest", "discover",
                                "-s", "tests", "-t", "tests", "-v"], cwd=envdir)
        print("\n== safety counters ==")
        subprocess.call([sys.executable, "tests/workload.py"], cwd=envdir)
        return code
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
