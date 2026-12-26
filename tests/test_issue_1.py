"""issue #1 的验收测试。用例名里的 ac_1_N 对应 issue 里的 AC-1-N。"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ("zhugeliang", "split-issue", "verify-issue", "retro-issue")
CHECK_AC = ROOT / "skills" / "verify-issue" / "scripts" / "check_ac.py"


def run_check(directory, acceptance, cases, writes_report=True):
    """acceptance: [(编号, 验证方式)]；cases: [(用例名, "pass"、"skipped" 或 "failure")]。"""
    rows = "".join("| %s | 操作 | 结果 | %s |\n" % item for item in acceptance)
    (directory / "issue.md").write_text(
        "## 验收项\n\n| 编号 | 前提和操作 | 期望结果 | 验证方式 |\n|---|---|---|---|\n" + rows,
        encoding="utf-8")
    body = "".join(
        '<testcase name="%s">%s</testcase>' % (name, "" if outcome == "pass" else "<%s/>" % outcome)
        for name, outcome in cases)
    (directory / "report.xml").write_text("<testsuite/>", encoding="utf-8")  # 上一次留下的旧报告
    (directory / "make.py").write_text(
        "open('report.xml', 'w', encoding='utf-8').write(%r)" % ("<testsuite>%s</testsuite>" % body),
        encoding="utf-8")
    command = '"%s" %s' % (sys.executable, "make.py" if writes_report else "-c pass")
    return subprocess.run(
        [sys.executable, str(CHECK_AC), "issue.md", command, "report.xml"],
        cwd=str(directory), capture_output=True, text=True, encoding="utf-8")


def test_ac_1_1_zhugeliang_points_to_agents_md():
    text = (ROOT / "skills" / "zhugeliang" / "SKILL.md").read_text(encoding="utf-8")
    assert "AGENTS.md" in text
    for removed in ("流畅长文或用户点头", "用户可以在不完全理解时显式委托", "**补齐领域理解**"):
        assert removed not in text


def test_ac_1_5_every_skill_is_well_formed():
    for name in SKILLS:
        folder = ROOT / "skills" / name
        text = (folder / "SKILL.md").read_text(encoding="utf-8")
        header = re.match(r"---\n(.*?)\n---\n", text, re.S).group(1)
        fields = dict(line.split(":", 1) for line in header.splitlines())
        assert fields["name"].strip() == name
        assert 0 < len(fields["description"].strip()) <= 1024
        for reference in re.findall(r"(?:references|scripts|checklists)/[\w.\-]*", text):
            assert (folder / reference).exists(), "%s 引用的 %s 不存在" % (name, reference)


def test_ac_1_6_all_passing_exits_zero(tmp_path):
    result = run_check(tmp_path, [("AC-7-1", "自动"), ("AC-7-2", "自动")],
                       [("test_ac_7_1_a", "pass"), ("test_ac_7_2_b", "pass")])
    assert result.returncode == 0, result.stdout


def test_ac_1_7_missing_skipped_or_failed_blocks(tmp_path):
    for outcome, label in ((None, "没有用例"), ("skipped", "跳过"), ("failure", "失败")):
        cases = [("test_ac_7_1_a", "pass")] + ([("test_ac_7_2_b", outcome)] if outcome else [])
        result = run_check(tmp_path, [("AC-7-1", "自动"), ("AC-7-2", "自动")], cases)
        assert result.returncode == 1, result.stdout
        assert "AC-7-2: " + label in result.stdout


def test_ac_1_8_stale_report_is_rejected(tmp_path):
    result = run_check(tmp_path, [("AC-7-1", "自动")], [("test_ac_7_1_a", "pass")], writes_report=False)
    assert result.returncode == 1
    assert "没有生成新的报告" in result.stdout


def test_ac_1_9_manual_item_is_listed_not_failed(tmp_path):
    result = run_check(tmp_path, [("AC-7-1", "自动"), ("AC-7-2", "人工")], [("test_ac_7_1_a", "pass")])
    assert result.returncode == 0, result.stdout
    assert "人工项: AC-7-2" in result.stdout


def test_ac_1_10_other_issue_cases_do_not_count(tmp_path):
    others = [("test_ac_6_1_old", "pass"), ("test_ac_17_1_x", "pass"), ("test_ac_7_12_y", "pass")]
    result = run_check(tmp_path, [("AC-7-1", "自动")], others)
    assert result.returncode == 1, result.stdout
    assert "AC-7-1: 没有用例" in result.stdout


def test_ac_1_11_adrs_are_complete():
    adrs = sorted((ROOT / "docs" / "adr").glob("*.md"))
    assert len(adrs) >= 3
    for path in adrs:
        text = path.read_text(encoding="utf-8")
        for part in ("状态：", "## 背景", "## 决定", "## 后果"):
            assert part in text, "%s 缺少 %s" % (path.name, part)
