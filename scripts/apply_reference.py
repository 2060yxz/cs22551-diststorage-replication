#!/usr/bin/env python3
"""Apply `solution/patch.diff` to a throw-away copy of `env/`.

The copy is written to a temporary directory whose path is printed on the
first line, so a caller can pick it up.  Nothing inside the repository is
modified.
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="cs22551-apply-")
    envdir = os.path.join(target, "env")
    if os.path.exists(envdir):
        shutil.rmtree(envdir)
    shutil.copytree(os.path.join(ROOT, "env"), envdir,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    code = subprocess.call(["git", "apply", "-v",
                            os.path.join(ROOT, "solution/patch.diff")], cwd=envdir)
    if code:
        print("patch did not apply")
        return code
    print(envdir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
