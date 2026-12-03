#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
negative_check.py  --  prove check_checklist.py is not a hollow test.

Applies three deliberate mutations to copies of checklist.md and asserts that
each one turns the corresponding AC red, then restores the pristine file and
asserts the full check returns green again.

  mutation 1: delete the 在线客服 row            -> AC1 must FAIL
  mutation 2: delete the 用户发布内容审核 column  -> AC2 must FAIL
  mutation 3: delete the course fallback items    -> AC3 must FAIL
  restore   : original checklist.md               -> RESULT: PASS
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "checklist.md"
CHECKER = ROOT / "tools" / "check_checklist.py"


def run_checker(path):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    out = subprocess.run(
        [sys.executable, str(CHECKER), str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    return out.returncode, (out.stdout or "") + (out.stderr or "")


def last_result(output):
    lines = [l.strip() for l in output.splitlines() if l.strip()]
    return lines[-1] if lines else ""


def mutate_drop_kefu(text):
    lines = text.splitlines()
    kept = [l for l in lines if not l.strip().startswith("| 在线客服 |")]
    return "\n".join(kept)


def mutate_drop_ugc_column(text):
    m = re.search(r"<!--\s*BEGIN:CATEGORY-TABLE\s*-->(.*?)<!--\s*END:CATEGORY-TABLE\s*-->", text, re.S)
    if not m:
        raise SystemExit("CATEGORY-TABLE block not found")
    block = m.group(1)
    rebuilt = []
    for raw in block.strip().splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            rebuilt.append(raw)
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if cells and cells[-1] == "用户发布内容审核":
            cells = cells[:-1]          # header: drop last column
        elif all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            cells = cells[:-1]          # separator: drop last column
        else:
            cells = cells[:-1]          # data rows: drop last cell
        rebuilt.append("| " + " | ".join(cells) + " |")
    new_block = "\n" + "\n".join(rebuilt) + "\n"
    return text[:m.start(1)] + new_block + text[m.end(1):]


def mutate_drop_course_fallback(text):
    def repl(m):
        return "<!-- BEGIN:COURSE-FALLBACK -->\n<!-- END:COURSE-FALLBACK -->"
    return re.sub(
        r"<!--\s*BEGIN:COURSE-FALLBACK\s*-->.*?<!--\s*END:COURSE-FALLBACK\s*-->",
        repl,
        text,
        flags=re.S,
    )


def main():
    original = DOC.read_text(encoding="utf-8")
    cases = [
        ("AC1", mutate_drop_kefu, "FAIL"),
        ("AC2", mutate_drop_ugc_column, "FAIL"),
        ("AC3", mutate_drop_course_fallback, "FAIL"),
    ]
    all_ok = True
    print("== negative controls (each mutation must turn the AC red) ==")
    with tempfile.TemporaryDirectory() as td:
        for name, fn, expect in cases:
            mutated = fn(original)
            tmp = Path(td) / ("mut_%s.md" % name)
            tmp.write_text(mutated, encoding="utf-8")
            rc, output = run_checker(tmp)
            res = last_result(output)
            ok = (res == "RESULT: FAIL") and rc != 0
            all_ok = all_ok and ok
            print("[%s] mutated result=%r exit=%d -> %s" % (name, res, rc, "OK(red)" if ok else "BAD(not red)"))
    # restore pristine
    rc, output = run_checker(DOC)
    res = last_result(output)
    restore_ok = (res == "RESULT: PASS") and rc == 0
    print("[restore] original result=%r exit=%d -> %s" % (res, rc, "OK(green)" if restore_ok else "BAD"))
    all_ok = all_ok and restore_ok
    print("")
    if all_ok:
        print("NEGATIVE RESULT: PASS")
        return 0
    print("NEGATIVE RESULT: FAIL")
    return 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
