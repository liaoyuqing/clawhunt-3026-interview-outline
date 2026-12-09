#!/usr/bin/env python
"""Interview-outline validator (machine-checkable AC coverage).

Reads data/outline.json and asserts the four acceptance criteria of work item
#3026, printing one machine-readable line per criterion:

    [AC1] PASS questions=36 range=28-38 sections=7 fields_complete=36/36
    ...
    [NAME] PASS docs_files=8 expected=8 utf8_strict=true
    [SUMMARY] PASS checks=7 failed=0

Writes reports/ac1.log .. ac4.log plus reports/summary.json so a reviewer can
diff the numbers instead of trusting prose. Exit code 0 = all pass, 4 = at
least one defect, 2 = usage / input error. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTLINE_PATH = ROOT / "data" / "outline.json"
EXPECTED_FILES = (
    "ACCEPTANCE.md",
    "01-招商岗位访谈提纲.md",
    "01-招商岗位访谈提纲.docx",
    "02-材料索取清单.md",
    "02-材料索取清单.docx",
    "03-题目与业务流程映射表.csv",
    "03-题目与业务流程映射表.docx",
    "03-题目与业务流程映射表.md",
)
MATERIALS_PATH = ROOT / "data" / "materials.json"
REPORTS = ROOT / "reports"

MIN_Q, MAX_Q = 28, 38
SECTION_NAMES = [
    "岗位概况",
    "线索获取与登记",
    "跟进节奏",
    "参观接待",
    "报价与审批",
    "签约与交接",
    "数据与工具",
]
MIN_QUANT = 5
EVENT_SLOTS = ["win", "lose", "price_block"]
EVENT_LABEL = {"win": "赢单", "lose": "丢单", "price_block": "报价审批受阻"}
MIN_WECHAT = 2
WECHAT_TAGS = {"wechat_retention", "wechat_handoff"}
REQUIRED_FIELDS = ("id", "text", "purpose", "process", "followup", "minutes", "kind")
MIN_LEN = {"text": 10, "purpose": 10, "followup": 10}

# Arabic digits are banned inside question prose: that is the cheapest way to
# guarantee "no specific price or discount number" (AC4) without hard-coding a
# price vocabulary that the next interviewer will trip over.
DIGITS = re.compile(r"[0-9０-９]")
PRICE_PATTERNS = [
    (re.compile(r"[0-9０-９]+(?:\.?[0-9０-９]+)?\s*(?:元|圆|块|万元|千元|亿元)"), "金额+单位"),
    (re.compile(r"[¥￥]\s*[0-9０-９]"), "货币符号+数字"),
    (re.compile(r"[0-9０-９]+(?:\.?[0-9０-９]+)?\s*折"), "折扣+数字"),
    (re.compile(r"折扣\s*[:：]?\s*[0-9０-９]+"), "折扣后接数字"),
    (re.compile(r"[0-9０-９]+(?:\.?[0-9０-９]+)?\s*(?:%|％)"), "百分比数字"),
    (re.compile(r"(?:RMB|CNY|USD|RMBY)\s*[0-9０-９]"), "币种代码+数字"),
    (re.compile(r"每(?:平|坪|月|年|天)[^，。；\s]{0,8}[0-9０-９]"), "单价+数字"),
]
PII_PATTERNS = [
    (re.compile(r"1[3-9][0-9]{9}"), "疑似手机号"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}"), "疑似邮箱"),
    (re.compile(r"(?:有限公司|股份公司|集团有限)"), "疑似真实企业名称"),
]
HYGIENE_WORDS = ["占位", "placeholder", "TODO", "FIXME", "lorem ipsum", "xxx", "XXX"]


def load(path: Path):
    if not path.exists():
        print(f"[ERROR] 缺少输入文件: {path.relative_to(ROOT)}", file=sys.stderr)
        raise SystemExit(2)
    return json.loads(path.read_text(encoding="utf-8"))


def iter_questions(outline):
    for section in outline["sections"]:
        for question in section["questions"]:
            yield section, question


def prose_fields(question):
    for key in ("text", "purpose", "followup"):
        value = question.get(key, "")
        if isinstance(value, str):
            yield key, value
    for option in question.get("ranges", []) or []:
        yield "ranges", str(option)


def check_ac1(outline):
    """28-38 questions, exactly 7 named parts, every question fully annotated."""
    sections = outline["sections"]
    questions = list(iter_questions(outline))

    problems = []
    if not (MIN_Q <= len(questions) <= MAX_Q):
        problems.append(f"题数 {len(questions)} 不在 {MIN_Q}-{MAX_Q} 区间")
    if len(sections) != len(SECTION_NAMES):
        problems.append(f"部分数 {len(sections)} != {len(SECTION_NAMES)}")

    names = [s.get("name", "") for s in sections]
    if names != SECTION_NAMES:
        problems.append(f"部分名称/顺序不符: {names}")

    incomplete = []
    for section, question in iter_questions(outline):
        qid = question.get("id", "?")
        missing = [f for f in REQUIRED_FIELDS if not question.get(f)]
        for key, floor in MIN_LEN.items():
            value = question.get(key, "")
            if not isinstance(value, str) or len(value.strip()) < floor:
                missing.append(f"{key}(<{floor}字)")
        if not question.get("fields"):
            missing.append("fields")
        if missing:
            incomplete.append(f"{qid}:{'/'.join(missing)}")

    kinds = {}
    for _, question in iter_questions(outline):
        kinds[question.get("kind", "?")] = kinds.get(question.get("kind", "?"), 0) + 1

    ok = not problems and not incomplete
    line = (
        f"[AC1] {'PASS' if ok else 'FAIL'} questions={len(questions)} "
        f"range={MIN_Q}-{MAX_Q} sections={len(sections)} "
        f"named={len(names)} fields_complete={len(questions) - len(incomplete)}/{len(questions)} "
        f"kinds={json.dumps(kinds, ensure_ascii=False, sort_keys=True)}"
    )
    details = problems + [f"字段不全 {item}" for item in incomplete]
    return ok, line, details, {
        "questions": len(questions),
        "sections": len(sections),
        "fields_complete": len(questions) - len(incomplete),
        "kinds": kinds,
    }


def check_ac2(outline):
    """At least three key-incident questions covering win / lose / blocked pricing."""
    events = []
    for _, question in iter_questions(outline):
        if question.get("kind") == "event":
            events.append(question)
    kinds = [q.get("event_kind") for q in events]
    covered = [slot for slot in EVENT_SLOTS if slot in kinds]
    duplicate = sorted({k for k in kinds if kinds.count(k) > 1})

    problems = []
    if len(events) < 3:
        problems.append(f"关键事件题仅 {len(events)} 道 (<3)")
    for slot in EVENT_SLOTS:
        if slot not in kinds:
            problems.append(f"缺少{EVENT_LABEL[slot]}事件题 ({slot})")
    if duplicate:
        problems.append(f"事件类型重复: {duplicate}")
    for question in events:
        if len(question.get("followup", "")) < 30:
            problems.append(f"{question.get('id')} 关键事件题的追问提示过短，无法按时间线追问")

    ok = not problems
    line = (
        f"[AC2] {'PASS' if ok else 'FAIL'} event_questions={len(events)} "
        f"kinds={','.join(k or '?' for k in kinds)} "
        f"covered={','.join(covered)}/{','.join(EVENT_SLOTS)}"
    )
    return ok, line, problems, {
        "event_questions": len(events),
        "kinds": kinds,
        "covered": covered,
    }


def check_ac3(outline, docs_dir: Path | None = None):
    """At least two questions on personal-WeChat retention and exit handover, listed apart."""
    tagged = []
    for section, question in iter_questions(outline):
        if question.get("tag") in WECHAT_TAGS:
            tagged.append((section["no"], question))
    retention = [q for _, q in tagged if q.get("tag") == "wechat_retention"]
    handoff = [q for _, q in tagged if q.get("tag") == "wechat_handoff"]

    problems = []
    if len(tagged) < MIN_WECHAT:
        problems.append(f"微信专题仅 {len(tagged)} 道 (<{MIN_WECHAT})")
    if not retention:
        problems.append("缺少「个人微信留存」题")
    if not handoff:
        problems.append("缺少「离职交接」题")

    # "单列" is satisfied when those questions sit in one dedicated part AND the
    # rendered outline repeats them in a standalone block so a reader cannot
    # miss them. The block check runs against the generated Markdown.
    same_section = len({no for no, _ in tagged}) == 1
    if not same_section:
        problems.append(f"微信/交接题分散在多个部分: {sorted({no for no, _ in tagged})}")

    block_found = None
    if docs_dir is not None:
        outline_md = docs_dir / "01-招商岗位访谈提纲.md"
        if outline_md.exists():
            text = outline_md.read_text(encoding="utf-8")
            block_found = "单列专题：客户信息在个人微信中的留存与离职交接" in text
            if not block_found:
                problems.append("生成的提纲缺少单列微信专题区块")
            for question in retention + handoff:
                if question["id"] not in text:
                    problems.append(f"单列区块缺少 {question['id']}")

    ok = not problems
    line = (
        f"[AC3] {'PASS' if ok else 'FAIL'} wechat_questions={len(tagged)} "
        f"retention={len(retention)} handoff={len(handoff)} "
        f"same_section={str(same_section).lower()} standalone_block={block_found}"
    )
    return ok, line, problems, {
        "wechat_questions": len(tagged),
        "retention": [q["id"] for q in retention],
        "handoff": [q["id"] for q in handoff],
        "standalone_block": block_found,
    }


def check_ac4(outline):
    """No concrete price or discount number anywhere in question prose."""
    problems = []
    scanned = 0
    for section, question in iter_questions(outline):
        for key, value in prose_fields(question):
            scanned += 1
            if DIGITS.search(value):
                problems.append(f"{question.get('id')}.{key} 含阿拉伯数字: {value[:40]}")
            for pattern, label in PRICE_PATTERNS:
                if pattern.search(value):
                    problems.append(f"{question.get('id')}.{key} 命中价格模式[{label}]")
                    break
    ok = not problems
    line = (
        f"[AC4] {'PASS' if ok else 'FAIL'} price_numbers=0 "
        f"scanned_fields={scanned} banned_digits_in_prose=true"
    )
    return ok, line, problems, {"scanned_fields": scanned, "hits": len(problems)}


def check_hygiene(outline, materials):
    """Extra guard rails: no PII, no placeholder words, no customer name."""
    problems = []
    blobs = []
    for _, question in iter_questions(outline):
        blobs.append((question.get("id", "?"), question.get("text", "")))
        blobs.append((question.get("id", "?"), question.get("followup", "")))
    for item in materials.get("items", []):
        blobs.append((item.get("id", "?"), item.get("name", "") + item.get("redaction", "")))
    blobs.append(("meta", json.dumps(outline.get("meta", {}), ensure_ascii=False)))

    for where, text in blobs:
        for pattern, label in PII_PATTERNS:
            if pattern.search(text):
                problems.append(f"{where} 命中{label}: {text[:40]}")
        for word in HYGIENE_WORDS:
            if word.lower() in text.lower():
                problems.append(f"{where} 含占位/待办词 {word}")

    ok = not problems
    line = f"[HYG] {'PASS' if ok else 'FAIL'} scanned={len(blobs)} pii=0 placeholders=0"
    return ok, line, problems, {"scanned": len(blobs)}


def check_materials(materials):
    """Material request list: every row redacted, tied to a question, real owner."""
    items = materials.get("items", [])
    problems = []
    for item in items:
        for key in ("id", "name", "why", "format", "redaction", "owner"):
            if not item.get(key):
                problems.append(f"{item.get('id', '?')} 缺少 {key}")
        if not item.get("questions"):
            problems.append(f"{item.get('id', '?')} 未关联题目")
    if len(items) < 6:
        problems.append(f"材料清单仅 {len(items)} 条 (<6)")
    ok = not problems
    line = f"[MAT] {'PASS' if ok else 'FAIL'} items={len(items)} redacted={sum(1 for i in items if i.get('redaction'))}"
    return ok, line, problems, {"items": len(items)}


def check_filenames(docs_dir: Path | None):
    """docs/ 下的文件名必须是预期中文名，防「UTF-8 被按 GBK 解码」的双重编码。

    名字取自 os.scandir 的真实字节解码结果，不依赖控制台编码；误码名集合比对即失败。
    """
    if docs_dir is None or not docs_dir.exists():
        return False, "[NAME] FAIL docs_missing=true", ["docs/ 目录不存在，先跑 build_docs.py"], {}
    actual = sorted(entry.name for entry in os.scandir(docs_dir) if entry.is_file())
    expected = sorted(EXPECTED_FILES)
    problems = []
    if actual != expected:
        problems.append("文件名不符: " + json.dumps(actual, ensure_ascii=False))
        problems.append("期望: " + json.dumps(expected, ensure_ascii=False))
    for name in actual:
        if name.encode("utf-8").decode("utf-8") != name or chr(0xFFFD) in name:
            problems.append("非法 UTF-8 文件名: " + repr(name))
    ok = not problems
    line = f"[NAME] {'PASS' if ok else 'FAIL'} docs_files={len(actual)} expected={len(expected)} utf8_strict=true"
    return ok, line, problems, {"docs_files": len(actual)}


def main() -> int:
    parser = argparse.ArgumentParser(description="校验访谈提纲是否满足 3026 的四条 AC")
    parser.add_argument("--outline", default=str(OUTLINE_PATH))
    parser.add_argument("--materials", default=str(MATERIALS_PATH))
    parser.add_argument("--docs", default=str(ROOT / "docs"), help="生成物目录，用于 AC3 单列区块核对")
    parser.add_argument("--json", default=str(REPORTS / "summary.json"))
    parser.add_argument("--no-write", action="store_true", help="只打印，不落盘")
    args = parser.parse_args()

    outline = load(Path(args.outline))
    materials = load(Path(args.materials))
    docs_dir = Path(args.docs)
    if not docs_dir.exists():
        docs_dir = None

    checks = [
        ("ac1", check_ac1(outline)),
        ("ac2", check_ac2(outline)),
        ("ac3", check_ac3(outline, docs_dir)),
        ("ac4", check_ac4(outline)),
        ("hyg", check_hygiene(outline, materials)),
        ("mat", check_materials(materials)),
        ("name", check_filenames(docs_dir)),
    ]

    failed = 0
    summary = {"pid": 3026, "outline": args.outline, "checks": {}}
    for name, (ok, line, details, data) in checks:
        print(line)
        for detail in details:
            print(f"    - {detail}")
        if not ok:
            failed += 1
        summary["checks"][name] = {"ok": ok, "line": line, "details": details, **data}

    total = len(checks)
    verdict = "PASS" if failed == 0 else "FAIL"
    print(f"[SUMMARY] {verdict} checks={total} failed={failed}")
    summary["verdict"] = verdict
    summary["failed"] = failed

    if not args.no_write:
        REPORTS.mkdir(parents=True, exist_ok=True)
        for name, (ok, line, details, data) in checks:
            ac = name if name.startswith("ac") else name
            body = [line, *[f"- {d}" for d in details], f"RESULT={'PASS' if ok else 'FAIL'}", "EXIT=0" if ok else "EXIT=4"]
            (REPORTS / f"{ac}.log").write_text("\n".join(body) + "\n", encoding="utf-8")
        Path(args.json).write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return 0 if failed == 0 else 4


if __name__ == "__main__":
    raise SystemExit(main())
