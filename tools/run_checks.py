#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_checks.py -- run every check/build step and capture REAL output into
docs/checks/*.log. Each log records: command, cwd, python version, start time,
exit_code, full stdout/stderr, and the last non-empty line as SUMMARY.
"""
import datetime
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "docs" / "checks"
CHECKS.mkdir(parents=True, exist_ok=True)


def run_step(name, argv, log_name):
    started = datetime.datetime.now().isoformat(timespec="seconds")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.run(
        argv, cwd=str(ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", env=env,
    )
    out = proc.stdout or ""
    err = proc.stderr or ""
    lines = [l for l in (out + "\n" + err).splitlines() if l.strip()]
    summary = lines[-1].strip() if lines else "(no output)"
    rel = [ ("python" if i == 0 else a) for i, a in enumerate(argv) ]
    log = []
    log.append("# %s" % name)
    log.append("command    : " + " ".join(rel))
    log.append("cwd        : " + str(ROOT))
    log.append("python     : %s" % platform.python_version())
    log.append("started    : " + started)
    log.append("exit_code  : %d" % proc.returncode)
    log.append("SUMMARY    : " + summary)
    log.append("---- stdout ----")
    log.append(out.rstrip())
    if err.strip():
        log.append("---- stderr ----")
        log.append(err.rstrip())
    (CHECKS / log_name).write_text("\n".join(log) + "\n", encoding="utf-8")
    print("[%s] exit=%d  SUMMARY: %s" % (name, proc.returncode, summary))
    return proc.returncode


def doc_stats():
    md = ROOT / "checklist.md"
    text = md.read_text(encoding="utf-8")
    chars = len(text)
    lines = text.count("\n") + 1
    sections = len(re.findall(r"^## ", text, re.M))
    subsec = len(re.findall(r"^### ", text, re.M))
    tables = text.count("<!-- BEGIN:")
    data = [
        "checklist.md char_count = %d" % chars,
        "checklist.md line_count = %d" % lines,
        "checklist.md h2_sections = %d" % sections,
        "checklist.md h3_subsections = %d" % subsec,
        "checklist.md marked_blocks = %d" % tables,
    ]
    (CHECKS / "doc-stats.log").write_text("\n".join(data) + "\n", encoding="utf-8")
    print("doc-stats: chars=%d lines=%d h2=%d h3=%d blocks=%d" % (chars, lines, sections, subsec, tables))


FORBIDDEN = ["localhost", "127.0.0.1", "0.0.0.0", "占位", "placeholder", "lorem", "TODO", "xxx", "cph_", "ghp_", "gho_"]


def forbidden_scan():
    targets = [
        ROOT / "checklist.md",
        ROOT / "README.md",
        ROOT / "tools" / "build_pdf.py",
        ROOT / "tools" / "check_checklist.py",
        ROOT / "tools" / "negative_check.py",
        ROOT / "tools" / "encoding_control.py",
    ]  # run_checks.py itself is excluded: it holds the forbidden-word literal list
    rows = []
    total = 0
    for t in targets:
        if not t.exists():
            continue
        txt = t.read_text(encoding="utf-8")
        hits = []
        for w in FORBIDDEN:
            if w.lower() in txt.lower():
                hits.append(w)
        total += len(hits)
        rows.append("%-28s hits=%d %s" % (t.name, len(hits), ",".join(hits)))
    # 40-hex sha scan
    sha_hits = 0
    for t in targets:
        if not t.exists():
            continue
        if re.search(r"\b[0-9a-f]{40}\b", t.read_text(encoding="utf-8")):
            sha_hits += 1
    rows.append("TOTAL forbidden_hits = %d" % total)
    rows.append("TOTAL forty_hex_sha_files = %d" % sha_hits)
    rows.append("RESULT: %s" % ("PASS" if total == 0 and sha_hits == 0 else "FAIL"))
    (CHECKS / "forbidden-scan.log").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("forbidden-scan: hits=%d sha_files=%d -> %s" % (total, sha_hits, "PASS" if total == 0 and sha_hits == 0 else "FAIL"))
    return 0 if (total == 0 and sha_hits == 0) else 1


def ac_states():
    log = (CHECKS / "check-checklist.log").read_text(encoding="utf-8")
    def grab(key):
        m = re.search(re.escape(key) + r"=([0-9]+)", log)
        return m.group(1) if m else "?"
    m = re.search(r"RESULT:\s*(PASS|FAIL)", log)
    overall = m.group(1) if m else "?"
    rows = [
        "AC | status_item | expected | measured | evidence_file",
        "AC1 | categories | 5 | %s | docs/checks/check-checklist.log" % grab("categories"),
        "AC1 | with_category | 5 | %s | docs/checks/check-checklist.log" % grab("with_category"),
        "AC1 | with_license | 5 | %s | docs/checks/check-checklist.log" % grab("with_license"),
        "AC2 | ugc_verdicts | 5 | %s | docs/checks/check-checklist.log" % grab("ugc_verdicts"),
        "AC2 | empty | 0 | %s | docs/checks/check-checklist.log" % grab("empty"),
        "AC3 | audio_fallback | >=2 | %s | docs/checks/check-checklist.log" % grab("audio_fallback"),
        "AC3 | course_fallback | >=2 | %s | docs/checks/check-checklist.log" % grab("course_fallback"),
        "ALL | overall | PASS | %s | docs/checks/check-checklist.log" % overall,
    ]
    (CHECKS / "ac-states.log").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("ac-states: overall=%s" % overall)


def main():
    rc = 0
    rc |= run_step("build_pdf", [sys.executable, str(ROOT / "tools" / "build_pdf.py")], "build-pdf.log")
    rc |= run_step("check_checklist", [sys.executable, str(ROOT / "tools" / "check_checklist.py")], "check-checklist.log")
    rc |= run_step("negative_check", [sys.executable, str(ROOT / "tools" / "negative_check.py")], "negative-check.log")
    rc |= run_step("encoding_control", [sys.executable, str(ROOT / "tools" / "encoding_control.py")], "encoding-control-run.log")
    doc_stats()
    ac_states()
    rc |= forbidden_scan()
    print("ALL DONE exit=%d" % rc)
    return rc


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
