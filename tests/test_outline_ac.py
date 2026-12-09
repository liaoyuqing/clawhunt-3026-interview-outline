"""pytest suite: the four acceptance criteria of work item #3026, machine-checked.

Run:  python -m pytest -q
Exit: 0 all green. Each test names the AC it guards so a reviewer can map a
failure straight back to the requirement text.
"""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DATA = ROOT / "data"
OUTLINE_MD = DOCS / "01-招商岗位访谈提纲.md"
OUTLINE_DOCX = DOCS / "01-招商岗位访谈提纲.docx"
MATERIALS_MD = DOCS / "02-材料索取清单.md"
MAPPING_MD = DOCS / "03-题目与业务流程映射表.md"
MAPPING_CSV = DOCS / "03-题目与业务流程映射表.csv"

SECTION_NAMES = ["岗位概况", "线索获取与登记", "跟进节奏", "参观接待", "报价与审批", "签约与交接", "数据与工具"]
DIGITS = re.compile(r"[0-9０-９]")
PRICE_HINTS = [
    re.compile(r"[0-9０-９]\s*(?:元|万元|块)"),
    re.compile(r"[0-9０-９]\s*折"),
    re.compile(r"[¥￥]"),
    re.compile(r"[0-9０-９]\s*[%％]"),
]


@pytest.fixture(scope="session")
def outline():
    return json.loads((DATA / "outline.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def materials():
    return json.loads((DATA / "materials.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def questions(outline):
    return [q for s in outline["sections"] for q in s["questions"]]


# ---------------------------------------------------------------- AC1
def test_ac1_question_count_in_range(questions):
    """AC1: 28–38 题。"""
    assert 28 <= len(questions) <= 38, f"题数 {len(questions)} 越界"


def test_ac1_exactly_seven_named_sections(outline):
    """AC1: 分 7 个部分，名称与需求一致且有序。"""
    assert [s["name"] for s in outline["sections"]] == SECTION_NAMES


def test_ac1_every_question_has_required_annotations(questions):
    """AC1: 每题标注提问目的、对应业务流程、追问提示。"""
    missing = []
    for q in questions:
        for key in ("purpose", "process", "followup", "text", "fields", "minutes"):
            if not q.get(key):
                missing.append((q["id"], key))
    assert not missing, f"缺字段: {missing}"


def test_ac1_question_ids_unique_and_sequential(questions):
    """题号从 Q01 连续编号，便于访谈记录与台账对齐。"""
    ids = [q["id"] for q in questions]
    assert len(set(ids)) == len(ids)
    assert ids == [f"Q{i:02d}" for i in range(1, len(ids) + 1)]


def test_ac1_core_questions_fit_sixty_minutes(questions):
    """★ 必问题合计不超过 60 分钟（开场/收尾另计，见提纲时间分配表）。"""
    core_minutes = sum(q["minutes"] for q in questions if q.get("core"))
    assert core_minutes <= 57, f"必问题占用 {core_minutes} 分钟，留给开场收尾不足"


def test_ac1_each_section_has_questions_and_goal(outline):
    for section in outline["sections"]:
        assert section["questions"], f"第 {section['no']} 部分没有题目"
        assert len(section["goal"]) >= 10, f"第 {section['no']} 部分缺少目的说明"


# ---------------------------------------------------------------- AC2
def test_ac2_at_least_three_event_questions(questions):
    events = [q for q in questions if q["kind"] == "event"]
    assert len(events) >= 3, f"关键事件题仅 {len(events)} 道"


def test_ac2_events_cover_win_lose_and_blocked_pricing(questions):
    kinds = {q["event_kind"] for q in questions if q["kind"] == "event"}
    assert {"win", "lose", "price_block"} <= kinds, f"覆盖不全: {kinds}"


def test_ac2_event_questions_ask_for_timeline(questions):
    """关键事件题必须要求按时间线复述，否则拿不到可复盘的字段。"""
    for q in (q for q in questions if q["kind"] == "event"):
        assert "时间线" in q["followup"], f"{q['id']} 追问未要求时间线"
        assert len(q["followup"]) >= 30, f"{q['id']} 追问过短"


# ---------------------------------------------------------------- AC3
def test_ac3_two_plus_wechat_questions(questions):
    tagged = [q for q in questions if q.get("tag") in {"wechat_retention", "wechat_handoff"}]
    assert len(tagged) >= 2, f"微信/交接题仅 {len(tagged)} 道"
    assert any(q["tag"] == "wechat_retention" for q in tagged)
    assert any(q["tag"] == "wechat_handoff" for q in tagged)


def test_ac3_wechat_questions_are_in_one_section(questions, outline):
    """单列：这些题集中在一个部分内，并在提纲里有独立区块。"""
    sections = {s["no"] for s in outline["sections"] if any(q.get("tag") in {"wechat_retention", "wechat_handoff"} for q in s["questions"])}
    assert len(sections) == 1, f"分散在多个部分: {sections}"


def test_ac3_standalone_block_in_rendered_outline(questions):
    """生成的 Markdown / Word 必须有单列专题区块，且四道题都在其中。"""
    text = OUTLINE_MD.read_text(encoding="utf-8")
    marker = "单列专题：客户信息在个人微信中的留存与离职交接"
    assert marker in text
    block = text.split(marker, 1)[1]
    for q in (q for q in questions if q.get("tag") in {"wechat_retention", "wechat_handoff"}):
        assert q["id"] in block, f"单列区块缺 {q['id']}"
    from docx import Document

    doc_text = "\n".join(p.text for p in Document(str(OUTLINE_DOCX)).paragraphs)
    assert marker in doc_text, "Word 版缺少单列专题区块"


# ---------------------------------------------------------------- AC4
def test_ac4_no_arabic_digits_in_question_prose(questions):
    """题目、目的、追问正文不含阿拉伯数字——最直接地保证没有价格/折扣数值。"""
    offenders = []
    for q in questions:
        for key in ("text", "purpose", "followup"):
            if DIGITS.search(q[key]):
                offenders.append((q["id"], key, q[key][:30]))
        for option in q.get("ranges", []) or []:
            if DIGITS.search(option):
                offenders.append((q["id"], "ranges", option))
    assert not offenders, f"含数字: {offenders}"


def test_ac4_no_price_or_discount_tokens(questions):
    offenders = []
    for q in questions:
        blob = q["text"] + q["purpose"] + q["followup"] + " ".join(q.get("ranges", []) or [])
        for pattern in PRICE_HINTS:
            if pattern.search(blob):
                offenders.append((q["id"], pattern.pattern))
    assert not offenders, f"命中价格模式: {offenders}"


def test_ac4_pricing_questions_only_ask_about_rules_and_levels(questions):
    """第 5 部分的价格相关题目必须问规则/层级，不能问具体数字。"""
    pricing = [q for q in questions if q["process"] in {"价格政策", "折扣审批", "特殊条款审批", "报价单版本", "报价时效"}]
    assert len(pricing) >= 5, f"报价与审批部分题目过少: {len(pricing)}"
    for q in pricing:
        assert any(word in q["text"] + q["purpose"] for word in ("规则", "层级", "审批", "版本", "时限", "载体", "权限")), q["id"]


# ---------------------------------------------------------------- 交付物完整性
EXPECTED_DOC_FILES = {
    "01-招商岗位访谈提纲.md",
    "01-招商岗位访谈提纲.docx",
    "02-材料索取清单.md",
    "02-材料索取清单.docx",
    "03-题目与业务流程映射表.md",
    "03-题目与业务流程映射表.csv",
    "03-题目与业务流程映射表.docx",
    "ACCEPTANCE.md",
}


def test_deliverables_exist():
    for path in [OUTLINE_MD, OUTLINE_DOCX, MATERIALS_MD, MAPPING_MD, MAPPING_CSV]:
        assert path.exists(), f"缺交付物 {path.name}"
        assert path.stat().st_size > 0


def test_docs_filenames_are_expected_utf8():
    """文件名回归：docs/ 下的真实文件名必须逐字等于预期中文名。

    这条用例专门防「UTF-8 字节被按 GBK 解码再编码」的双重编码文件名：
    误码名会变成另一串字符，集合比对立刻失败。名字直接取自 os.scandir，
    不经过控制台编码，因此不会把真实缺陷掩盖成显示问题。
    """
    actual = {entry.name for entry in os.scandir(DOCS) if entry.is_file()}
    assert actual == EXPECTED_DOC_FILES, (
        "docs/ 文件名不符：" + repr(sorted(actual)) + " 期望 " + repr(sorted(EXPECTED_DOC_FILES))
    )
    for name in actual:
        raw = name.encode("utf-8")
        assert raw.decode("utf-8") == name, f"{name} 不是合法 UTF-8 文件名"
        assert "\ufffd" not in name, f"{name} 含替换字符"


def test_build_script_uses_literal_filenames():
    """渲染脚本必须用固定常量文件名，且末尾自带文件名回归检查。"""
    source = (ROOT / "scripts" / "build_docs.py").read_text(encoding="utf-8")
    for name in EXPECTED_DOC_FILES:
        assert name in source, f"build_docs.py 未写死文件名 {name}"
    assert "FILENAMES_OK" in source
    assert 'read_text(encoding="utf-8"' in source
    assert 'write_text(render_outline_md(outline), encoding="utf-8")' in source


def test_materials_list_is_redacted(materials):
    items = materials["items"]
    assert len(items) >= 6
    for item in items:
        assert item["redaction"], f"{item['id']} 未写脱敏要求"
        assert item["questions"], f"{item['id']} 未关联题号"
        assert item["owner"], f"{item['id']} 未写责任人"


def test_materials_cover_handoff_and_quote(outline, materials):
    """材料清单必须覆盖报价单模板与交接清单，这是需求点名的两项。"""
    names = " ".join(item["name"] for item in materials["items"])
    assert "报价单" in names
    assert "交接" in names


def test_mapping_csv_matches_question_count(questions):
    with MAPPING_CSV.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == len(questions)
    assert {row["question_id"] for row in rows} == {q["id"] for q in questions}
    for row in rows:
        assert row["business_process"], row["question_id"]
        assert row["db_fields"], row["question_id"]


def test_mapping_covers_all_seven_parts(outline):
    text = MAPPING_MD.read_text(encoding="utf-8")
    for name in SECTION_NAMES:
        assert name in text, f"映射表缺少 {name}"


def test_readme_documents_reproduce_commands():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for token in ("python scripts/build_docs.py", "python scripts/validate_outline.py", "pytest"):
        assert token in readme, f"README 缺少命令 {token}"


def test_validator_detects_mojibake_filename(tmp_path):
    """反向对照：把 docs 复制成带乱码名的一版，[NAME] 必须变红（EXIT=4）。

    乱码名用「UTF-8 字节被按 GBK 解码」的真实产物构造，不是随手编的假名字。
    """
    import shutil

    broken_docs = tmp_path / "docs"
    shutil.copytree(DOCS, broken_docs)
    good = broken_docs / "01-招商岗位访谈提纲.md"
    mojibake = good.name.encode("utf-8").decode("gbk", "strict")
    good.rename(broken_docs / mojibake)
    assert (broken_docs / mojibake).exists()
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "validate_outline.py"),
         "--docs", str(broken_docs), "--no-write"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(ROOT),
    )
    assert result.returncode == 4, result.stdout
    assert "[NAME] FAIL" in result.stdout


# ---------------------------------------------------------------- 校验脚本自身
def test_validator_script_passes():
    """独立复跑校验脚本，确认它不是只被 pytest 里的断言「手动对齐」过。"""
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "validate_outline.py"), "--no-write"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(ROOT),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "[SUMMARY] PASS" in result.stdout


def test_validator_detects_price_number(tmp_path):
    """反向对照：故意注入一个价格数字，校验脚本必须变红（EXIT=4）。"""
    outline = json.loads((DATA / "outline.json").read_text(encoding="utf-8"))
    outline["sections"][4]["questions"][0]["text"] += "每平 5 元可以吗"
    broken = tmp_path / "outline.json"
    broken.write_text(json.dumps(outline, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "validate_outline.py"),
         "--outline", str(broken), "--no-write"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(ROOT),
    )
    assert result.returncode == 4, result.stdout
    assert "[AC4] FAIL" in result.stdout


def test_validator_detects_question_shortfall(tmp_path):
    """反向对照：删到 26 题（<28），AC1 必须变红。"""
    outline = json.loads((DATA / "outline.json").read_text(encoding="utf-8"))
    outline["sections"][6]["questions"] = outline["sections"][6]["questions"][:2]
    outline["sections"][5]["questions"] = outline["sections"][5]["questions"][:2]
    outline["sections"][0]["questions"] = outline["sections"][0]["questions"][:2]
    broken = tmp_path / "outline_short.json"
    broken.write_text(json.dumps(outline, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "validate_outline.py"),
         "--outline", str(broken), "--no-write"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(ROOT),
    )
    assert result.returncode == 4, result.stdout
    assert "[AC1] FAIL" in result.stdout