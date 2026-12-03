#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_checklist.py  --  AC machine checks for S4-REV-003-2999 checklist.

Parses checklist.md structured blocks and asserts every acceptance criterion:
  AC1: 5 functional categories each carry a non-empty suggested category and license list
  AC2: 5 functional categories each carry a UGC-review verdict (starts with 是/否 + explanation)
  AC3: audio and course sections each carry a fallback block with >= 2 items

Final line is exactly:  RESULT: PASS   or   RESULT: FAIL
Exit code 0 on PASS, 1 on FAIL.
"""
import re
import sys
from pathlib import Path

DOC = Path(__file__).resolve().parent.parent / "checklist.md"

FUNC_NAMES = ["会员服务与活动报名", "资源信息发布", "在线客服", "音频节目", "课程报名"]


def read_doc(path=None):
    target = Path(path) if path else DOC
    if not target.exists():
        print("FAIL: checklist.md not found at", target)
        return None
    return target.read_text(encoding="utf-8")


def extract_block(text, tag):
    pattern = re.compile(
        r"<!--\s*BEGIN:" + re.escape(tag) + r"\s*-->(.*?)<!--\s*END:" + re.escape(tag) + r"\s*-->",
        re.S,
    )
    m = pattern.search(text)
    return m.group(1) if m else None


def parse_table(block):
    """Return list of row dicts keyed by header text; skips header and separator."""
    rows = []
    header = None
    for raw in block.strip().splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if header is None:
            header = cells
            continue
        # separator row: all cells are dashes/colons
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            continue
        rows.append(dict(zip(header, cells)))
    return header, rows


def check_ac1(text, fails):
    block = extract_block(text, "CATEGORY-TABLE")
    if block is None:
        fails.append("AC1: CATEGORY-TABLE block missing")
        print("AC1 categories=0 with_category=0 with_license=0")
        return
    header, rows = parse_table(block)
    if not header or "建议类目" not in header or "所需资质" not in header:
        fails.append("AC1: table missing 建议类目/所需资质 columns")
        print("AC1 categories=%d with_category=0 with_license=0" % len(rows))
        return
    names = [r.get("功能", "") for r in rows]
    categories = len(rows)
    with_category = sum(1 for r in rows if r.get("建议类目", "").strip())
    with_license = sum(1 for r in rows if r.get("所需资质", "").strip())
    print("AC1 categories=%d with_category=%d with_license=%d" % (categories, with_category, with_license))
    if categories != 5:
        fails.append("AC1: expected 5 category rows, got %d" % categories)
    missing = [n for n in FUNC_NAMES if n not in names]
    if missing:
        fails.append("AC1: missing function rows: " + ", ".join(missing))
    if with_category != 5:
        fails.append("AC1: %d/5 rows have empty 建议类目" % (5 - with_category))
    if with_license != 5:
        fails.append("AC1: %d/5 rows have empty 所需资质" % (5 - with_license))


def check_ac2(text, fails):
    block = extract_block(text, "CATEGORY-TABLE")
    if block is None:
        fails.append("AC2: CATEGORY-TABLE block missing")
        print("AC2 ugc_verdicts=0 empty=0")
        return
    header, rows = parse_table(block)
    if not header or "用户发布内容审核" not in header:
        fails.append("AC2: missing 用户发布内容审核 column")
        print("AC2 ugc_verdicts=0 empty=%d" % len(rows))
        return
    verdicts = 0
    empty = 0
    for r in rows:
        cell = r.get("用户发布内容审核", "").strip()
        # must start with 是 or 否 and carry an explanation (len > 4 after the marker)
        if not cell:
            empty += 1
            continue
        if (cell.startswith("是") or cell.startswith("否")) and len(cell) > 4:
            verdicts += 1
        else:
            empty += 1
    print("AC2 ugc_verdicts=%d empty=%d" % (verdicts, empty))
    if verdicts != 5:
        fails.append("AC2: expected 5 valid UGC verdicts, got %d" % verdicts)
    if empty != 0:
        fails.append("AC2: %d row(s) missing a proper UGC verdict" % empty)
    # cross-check each section 1.3 - 5.3 declares 判定：是/否
    for sec, name in zip(["1.3", "2.3", "3.3", "4.3", "5.3"], FUNC_NAMES):
        pat = re.compile(r"###\s*" + re.escape(sec) + r"\s*用户发布内容审核.*?判定：\*\*([是否])", re.S)
        m = pat.search(text)
        if not m:
            fails.append("AC2: section %s (%s) missing 判定：是/否" % (sec, name))


def count_items(block):
    """Count non-empty list items: lines beginning with an ordered marker."""
    n = 0
    for raw in block.splitlines():
        line = raw.strip()
        if re.match(r"^(\d+[.、)]|[-*+])\s+\S", line):
            n += 1
    return n


def check_ac3(text, fails):
    pairs = [("AUDIO-FALLBACK", "audio_fallback", 2), ("COURSE-FALLBACK", "course_fallback", 2)]
    counts = {}
    for tag, label, minimum in pairs:
        block = extract_block(text, tag)
        if block is None:
            counts[label] = 0
            fails.append("AC3: %s block missing" % tag)
            continue
        n = count_items(block)
        counts[label] = n
        if n < minimum:
            fails.append("AC3: %s has %d items, need >= %d" % (label, n, minimum))
    print("AC3 audio_fallback=%d course_fallback=%d"
          % (counts.get("audio_fallback", 0), counts.get("course_fallback", 0)))


def main():
    override = sys.argv[1] if len(sys.argv) > 1 else None
    text = read_doc(override)
    if text is None:
        print("RESULT: FAIL")
        return 1
    fails = []
    print("== AC1 ==")
    check_ac1(text, fails)
    print("== AC2 ==")
    check_ac2(text, fails)
    print("== AC3 ==")
    check_ac3(text, fails)
    print("")
    if fails:
        for f in fails:
            print("  - " + f)
        print("RESULT: FAIL")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
