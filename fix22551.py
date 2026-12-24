#!/usr/bin/env python3
"""Align the stale numbers in the CS-22551 repo with what the scripts actually print.

Findings (all reproduced on a clean clone of origin/main):
  * scripts/verify.py prints "28/28 checks passed", but README.md / rubric.md /
    docs/需求落点对照表.md still said 24/24 and "24 checks".
  * rubric.md C13 said "6 in the reference"; solution/patch.diff is 21 changed
    lines (+14/-7, 7 of them logic lines).
  * AC对照与复跑.md hard-coded the old commit 271bdf5 / 31 files while the repo
    HEAD had moved on.
Everything else (env/, solution/, tests) is left byte-identical.
"""
import io
import re

def edit(path, subs, regex_subs=()):
    s = io.open(path, encoding="utf-8").read()
    before = s
    for a, b in subs:
        if a not in s:
            raise SystemExit("anchor missing in %s: %r" % (path, a[:60]))
        s = s.replace(a, b)
    for pat, rep in regex_subs:
        s, n = re.subn(pat, rep, s)
        if n == 0:
            raise SystemExit("regex did not match in %s: %r" % (path, pat))
    if s == before:
        raise SystemExit("no change in %s" % path)
    io.open(path, "w", encoding="utf-8").write(s)
    print("patched", path)

edit("README.md", [
    ("python3 scripts/verify.py                                     # 24/24 checks passed",
     "python3 scripts/verify.py                                     # 28/28 checks passed"),
    ("24 checks in three groups:", "28 checks in three groups:"),
])

edit("rubric.md", [
    ("The verifier (`scripts/verify.py`, 24 checks) covers the mechanical ones; the",
     "The verifier (`scripts/verify.py`, 28 checks) covers the mechanical ones; the"),
    ("| C13 | <= 60 changed lines | 6 in the reference |",
     "| C13 | <= 60 changed lines | 21 in the reference (+14/-7, 7 logic lines) |"),
    ("| C13 | ≤ 60 changed lines | 6 in the reference |",
     "| C13 | ≤ 60 changed lines | 21 in the reference (+14/−7, 7 logic lines) |"),
])

edit("docs/需求落点对照表.md", [
    ("`24/24 checks passed`", "`28/28 checks passed`"),
    ("(24 mechanical checks)", "(28 mechanical checks)"),
    ("# 24/24 checks passed", "# 28/28 checks passed"),
])

edit("AC对照与复跑.md", [
    ("交付 commit：`271bdf5376f75c814c950abbbc46b1577893f857`（main）",
     "交付 commit：以 clone 后的 HEAD 为准（本文档随该提交同步）"),
    ("git rev-parse HEAD                      # 271bdf5376f75c814c950abbbc46b1577893f857",
     "git rev-parse HEAD                      # 回显该 commit"),
    ("git ls-tree -r --name-only HEAD | wc -l # 31",
     "git ls-tree -r --name-only HEAD | wc -l # 以 clone 后 HEAD 为准"),
    ("`solution/patch.diff`（20 行差异，7 行代码）",
     "`solution/patch.diff`（21 行变更，+14/−7，其中 7 行逻辑代码）"),
])
print("done")
