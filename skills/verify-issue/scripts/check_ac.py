#!/usr/bin/env python3
"""跑测试，并对照 issue 里的验收项逐条列出结果。

用法: python3 check_ac.py <issue.md> "<测试命令>" "<JUnit 报告路径，可用通配符>"

验收编号形如 AC-<issue号>-<序号>。用例名里带 AC-12-3 或 ac_12_3 就算对应 AC-12-3。
全部通过时退出码 0（人工项单独列出，不算失败），否则 1。只用标准库。
"""
import glob
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET


def acceptance(text):
    """读"## 验收项"下的表格，返回 [(编号, 验证方式)]。"""
    match = re.search(r"(?ms)^## 验收项[ \t]*\n(.*?)(?=^## |\Z)", text)
    items = []
    for line in match.group(1).splitlines() if match else []:
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if re.fullmatch(r"AC(-[A-Za-z0-9]+)+-\d+", cells[0]):
            items.append((cells[0], cells[-1]))
    return items


def run_tests(command, pattern):
    """只读本次运行新写出的报告，避免拿旧结果充数。"""
    before = {p: os.stat(p).st_mtime_ns for p in glob.glob(pattern, recursive=True)}
    sys.stdout.flush()
    code = subprocess.call(command, shell=True)
    fresh = [p for p in glob.glob(pattern, recursive=True) if os.stat(p).st_mtime_ns != before.get(p)]
    cases = []
    for path in fresh:
        for case in ET.parse(path).iter("testcase"):
            tags = {child.tag for child in case}
            if tags & {"failure", "error"}:
                outcome = "失败"
            elif "skipped" in tags:
                outcome = "跳过"
            else:
                outcome = "通过"
            cases.append((case.get("name", ""), outcome))
    return code, fresh, cases


def outcome_of(ac, cases):
    number = "[-_]".join(ac.split("-")[1:])
    pattern = re.compile(r"(?<![A-Za-z0-9])AC[-_]?%s(?![A-Za-z0-9])" % number, re.I)
    found = {outcome for name, outcome in cases if pattern.search(name)}
    for outcome in ("失败", "跳过"):
        if outcome in found:
            return outcome
    return "通过" if found else "没有用例"


def main(argv):
    if len(argv) != 4:
        print(__doc__)
        return 2
    issue, command, pattern = argv[1:]
    with open(issue, encoding="utf-8-sig") as f:
        items = acceptance(f.read())
    ids = [ac for ac, _ in items]
    if not ids or len(ids) != len(set(ids)):
        print("“## 验收项”下要有编号不重复的 AC-<issue号>-<序号> 表格行")
        return 1
    code, fresh, cases = run_tests(command, pattern)
    if not fresh:
        print("测试命令没有生成新的报告: " + pattern)
        return 1

    passed, manual = True, []
    print("\n## 验收结果")
    for ac, method in items:
        got = outcome_of(ac, cases)
        if method.startswith("人工") and got == "没有用例":
            manual.append(ac)
            got = "人工，待用户确认"
        elif got != "通过":
            passed = False
        print("- %s: %s" % (ac, got))
    if code != 0:
        passed = False
        print("- 测试命令退出码是 %d" % code)
    note = "；人工项: " + ", ".join(manual) if manual else ""
    print("结论: %s%s" % ("可以关闭" if passed else "不能关闭", note))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
