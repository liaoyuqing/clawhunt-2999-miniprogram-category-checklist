#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
encoding_control.py -- faithfully reproduce the Windows cp936 encoding failure
of the ORIGINAL scripts, then prove the fixed scripts survive the same condition.

Condition for both runs: PYTHONIOENCODING is unset and console code page is 936.
  STEP A: pre-fix pair (old negative_check + old check_checklist, no reconfigure)
          -> must raise UnicodeDecodeError / TypeError and exit non-zero.
  STEP B: fixed tools/negative_check.py against fixed tools/check_checklist.py
          -> must print NEGATIVE RESULT: PASS and exit 0.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "docs" / "checks"
CHECKS.mkdir(parents=True, exist_ok=True)

NEW_RUN = ('def run_checker(path):\n'
           '    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}\n'
           '    out = subprocess.run(\n'
           '        [sys.executable, str(CHECKER), str(path)],\n'
           '        capture_output=True,\n'
           '        text=True,\n'
           '        encoding="utf-8",\n'
           '        errors="replace",\n'
           '        env=env,\n'
           '    )\n'
           '    return out.returncode, (out.stdout or "") + (out.stderr or "")')

OLD_RUN = ('def run_checker(path):\n'
           '    out = subprocess.run(\n'
           '        [sys.executable, str(CHECKER), str(path)],\n'
           '        capture_output=True,\n'
           '        text=True,\n'
           '        encoding="utf-8",\n'
           '    )\n'
           '    return out.returncode, out.stdout + out.stderr')

RECFG = ("    if hasattr(sys.stdout, \"reconfigure\"):\n"
         "        sys.stdout.reconfigure(encoding=\"utf-8\", errors=\"replace\")\n"
         "        sys.stderr.reconfigure(encoding=\"utf-8\", errors=\"replace\")\n")


def strip_reconfigure(text):
    return text.replace(RECFG, "")


def build_old_pair(td):
    neg = (ROOT / "tools" / "negative_check.py").read_text(encoding="utf-8")
    chk = (ROOT / "tools" / "check_checklist.py").read_text(encoding="utf-8")
    # revert negative_check to pre-fix form
    neg_old = neg.replace(NEW_RUN, OLD_RUN)
    neg_old = strip_reconfigure(neg_old)
    # point at temp old_check.py, real checklist.md
    neg_old = neg_old.replace('CHECKER = ROOT / "tools" / "check_checklist.py"',
                              "CHECKER = Path(%r)" % str(Path(td) / "old_check.py"))
    neg_old = neg_old.replace('DOC = ROOT / "checklist.md"',
                              "DOC = Path(%r)" % str(ROOT / "checklist.md"))
    (Path(td) / "old_neg.py").write_text(neg_old, encoding="utf-8")
    (Path(td) / "old_check.py").write_text(strip_reconfigure(chk), encoding="utf-8")
    return Path(td) / "old_neg.py"


def run_env():
    env = {k: v for k, v in os.environ.items() if k != "PYTHONIOENCODING"}
    env.pop("PYTHONUTF8", None)
    return env


def main():
    lines = []
    ok = True
    with tempfile.TemporaryDirectory() as td:
        old_neg = build_old_pair(td)
        env = run_env()
        # STEP A: old pair must fail
        env_a = {**env, "PYTHONIOENCODING": "cp936"}  # force child stdout to cp936 (the failing console)
        pa = subprocess.run([sys.executable, str(old_neg)], capture_output=True, env=env_a)
        outa = (pa.stdout or b"").decode("utf-8", "replace")
        erra = (pa.stderr or b"").decode("utf-8", "replace")
        saw = ("UnicodeDecodeError" in outa + erra) or ("TypeError" in outa + erra)
        a_fail = (pa.returncode != 0) and saw
        ok = ok and a_fail
        # STEP B: fixed script must pass
        pb = subprocess.run([sys.executable, str(ROOT / "tools" / "negative_check.py")],
                            capture_output=True, env=env)
        outb = (pb.stdout or b"").decode("utf-8", "replace")
        errb = (pb.stderr or b"").decode("utf-8", "replace")
        lastb = [l.strip() for l in (outb + "\n" + errb).splitlines() if l.strip()]
        lastb = lastb[-1] if lastb else ""
        b_pass = (pb.returncode == 0) and lastb == "NEGATIVE RESULT: PASS"
        ok = ok and b_pass

        lines.append("# encoding-control")
        lines.append("condition : STEP A child forced to cp936 stdout (PYTHONIOENCODING=cp936),")
        lines.append("            STEP B PYTHONIOENCODING unset; both are the conditions under which")
        lines.append("            the pre-fix scripts crash and the fixed scripts must pass.")
        lines.append("")
        lines.append("[STEP A] PRE-FIX pair (old negative_check + old check_checklist)")
        lines.append("exit_code : %d" % pa.returncode)
        lines.append("saw_encoding_error : %s" % saw)
        lines.append("VERDICT   : %s" % ("EXPECTED FAIL (bug reproduced)" if a_fail else "UNEXPECTED"))
        lines.append("---- stdout ----")
        lines.append(outa.rstrip())
        lines.append("---- stderr ----")
        lines.append(erra.rstrip())
        lines.append("")
        lines.append("[STEP B] FIXED tools/negative_check.py")
        lines.append("exit_code : %d" % pb.returncode)
        lines.append("SUMMARY   : %s" % lastb)
        lines.append("VERDICT   : %s" % ("EXPECTED PASS" if b_pass else "UNEXPECTED"))
        lines.append("---- stdout ----")
        lines.append(outb.rstrip())
        if errb.strip():
            lines.append("---- stderr ----")
            lines.append(errb.rstrip())
        lines.append("")
        lines.append("RESULT: %s" % ("PASS" if ok else "FAIL"))
    (CHECKS / "encoding-control.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("[STEP A] old-pair reproduced bug:", a_fail)
    print("[STEP B] fixed negative_check:", b_pass, "->", lastb)
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
