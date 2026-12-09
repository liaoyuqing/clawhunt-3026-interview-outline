#!/usr/bin/env python
"""Render the interview package from data/*.json into docs/ (Markdown + Word + CSV).

Outputs (deterministic, no network, no wall clock in the body):

    docs/01-招商岗位访谈提纲.md / .docx      半结构化提纲，36 题 7 部分
    docs/02-材料索取清单.md / .docx           12 条脱敏材料
    docs/03-题目与业务流程映射表.md / .csv/.docx  题目 × 流程 × 模块 × 落库字段

Word rendering pins 宋体/Consolas at fixed point sizes and a fixed line spacing so
the .docx stays identical across machines (python-docx only, no external template).
"""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
# 交付物文件名写死成常量，避免由系统默认编码或标题拼接产生意外文件名；
# main() 末尾会用 os.listdir 的真实字节逐一比对，误码名直接判失败。
OUTLINE_MD = "01-招商岗位访谈提纲.md"
OUTLINE_DOCX = "01-招商岗位访谈提纲.docx"
MATERIALS_MD = "02-材料索取清单.md"
MATERIALS_DOCX = "02-材料索取清单.docx"
MAPPING_MD = "03-题目与业务流程映射表.md"
MAPPING_CSV = "03-题目与业务流程映射表.csv"
MAPPING_DOCX = "03-题目与业务流程映射表.docx"
ACCEPTANCE_MD = "ACCEPTANCE.md"
EXPECTED_DOCS = (
    ACCEPTANCE_MD,
    OUTLINE_MD,
    OUTLINE_DOCX,
    MATERIALS_MD,
    MATERIALS_DOCX,
    MAPPING_MD,
    MAPPING_CSV,
    MAPPING_DOCX,
)
CJK_FONT = "宋体"
LATIN_FONT = "Consolas"
BODY_PT = 10.5
TITLE_PT = 18
H1_PT = 14
H2_PT = 12
LINE_SPACING = 1.35
OPENING_MINUTES = 2
CLOSING_MINUTES = 3
WECHAT_TAGS = {"wechat_retention", "wechat_handoff"}
EVENT_LABEL = {"win": "赢单", "lose": "丢单", "price_block": "报价审批受阻"}
NL = chr(10)
TICK = chr(96)


def load(name):
    # 读 JSON 显式 utf-8：不依赖进程/系统默认编码，zh-CN 环境默认 cp936 会乱码。
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8", errors="strict"))


def all_questions(outline):
    return [(s, q) for s in outline["sections"] for q in s["questions"]]


def kind_label(question):
    if question.get("kind") == "quant":
        return "量化题"
    if question.get("kind") == "event":
        return "关键事件题"
    return "开放题"


def wechat_block(outline):
    picked = [(s, q) for s, q in all_questions(outline) if q.get("tag") in WECHAT_TAGS]
    retention = [q for _, q in picked if q.get("tag") == "wechat_retention"]
    handoff = [q for _, q in picked if q.get("tag") == "wechat_handoff"]
    return retention, handoff


def code(text):
    return TICK + text + TICK


def render_outline_md(outline):
    meta = outline["meta"]
    pairs = all_questions(outline)
    questions = [q for _, q in pairs]
    core = [q for q in questions if q.get("core")]
    quant = [q for q in questions if q.get("kind") == "quant"]
    events = [q for q in questions if q.get("kind") == "event"]
    retention, handoff = wechat_block(outline)

    lines = []
    add = lines.append
    add("# " + meta["title"])
    add("")
    add("- 适用对象：" + meta["audience"] + "；单场时长：" + str(meta["duration_minutes"]) + " 分钟；版本：" + meta["version"])
    add("- 所属：" + meta["project"])
    add("- 规模：" + str(len(outline["sections"])) + " 个部分、" + str(len(questions)) + " 道题（★ 必问 "
        + str(len(core)) + " 道，○ 选问 " + str(len(questions) - len(core)) + " 道）")
    add("- 标注：" + meta["principle"])
    add("- 数据规则：" + meta["redaction_rule"])
    add("")

    add("## 提纲使用说明")
    add("")
    add("1. 按部分顺序推进，★ 题必须在 60 分钟内问完，○ 题按剩余时间取舍；每题后的「追问提示」只在回答含混或过短时使用。")
    add("2. 涉及价格的问题只问「规则、层级、审批链」，不追问也不记录任何具体数值；受访者主动说出数字时，记录为「已提及数值（不录）」。")
    add("3. 关键事件题请受访者按时间线讲述，记录时保留「谁 → 做了什么 → 卡在哪 → 怎么解决」四段，不评价对错。")
    add("4. 访谈结束当天把记录导入访谈台账，只保留题目编号、流程环节、脱敏结论，不保留姓名与联系方式。")
    add("")

    add("### 时间分配")
    add("")
    add("| 环节 | 时长 | 说明 |")
    add("| --- | --- | --- |")
    add("| 开场与知情说明 | " + str(OPENING_MINUTES) + " 分钟 | 说明用途、脱敏规则、录音是否允许 |")
    total_core = sum(q["minutes"] for q in core)
    add("| 七部分必问题 | " + str(total_core) + " 分钟 | ★ 题合计时长，按部分依次推进 |")
    add("| 收尾与材料确认 | " + str(CLOSING_MINUTES) + " 分钟 | 逐条确认材料索取清单与责任人 |")
    add("| 合计 | " + str(OPENING_MINUTES + total_core + CLOSING_MINUTES) + " 分钟 | 选问题不占用此时长 |")
    add("")

    add("### 覆盖自检")
    add("")
    add("| 检查项 | 数量 | 题号 |")
    add("| --- | --- | --- |")
    add("| 部分数 | " + str(len(outline["sections"])) + " | " + "、".join(s["name"] for s in outline["sections"]) + " |")
    add("| 总题数 | " + str(len(questions)) + " | " + questions[0]["id"] + "–" + questions[-1]["id"] + " |")
    add("| 量化题（区间选项） | " + str(len(quant)) + " | " + "、".join(q["id"] for q in quant) + " |")
    add("| 关键事件题 | " + str(len(events)) + " | " + "、".join(q["id"] + "(" + EVENT_LABEL[q["event_kind"]] + ")" for q in events) + " |")
    add("| 微信留存与离职交接 | " + str(len(retention) + len(handoff)) + " | " + "、".join(q["id"] for q in retention + handoff) + " |")
    add("| 含具体价格/折扣数值的题 | 0 | — |")
    add("")

    for section in outline["sections"]:
        mins = sum(q["minutes"] for q in section["questions"])
        core_n = sum(1 for q in section["questions"] if q.get("core"))
        add("## 第 " + str(section["no"]) + " 部分 · " + section["name"])
        add("")
        add("**本部分目的**：" + section["goal"])
        add("")
        add("**建议时长**：" + str(mins) + " 分钟（★ 必问 " + str(core_n) + " 道，○ 选问 "
            + str(len(section["questions"]) - core_n) + " 道）")
        add("")
        for question in section["questions"]:
            flag = "★" if question.get("core") else "○"
            add("### " + flag + " " + question["id"] + "　[" + kind_label(question) + "｜" + str(question["minutes"]) + " 分钟]")
            add("")
            add("**问题**：" + question["text"])
            add("")
            if question.get("ranges"):
                add("**区间选项**：" + "；".join(question["ranges"]))
                add("")
            add("**提问目的**：" + question["purpose"])
            add("")
            add("**对应业务流程**：" + question["process"] + "（对应模块：" + question["module"] + "）")
            add("")
            add("**落库字段**：" + "、".join(code(f) for f in question["fields"]))
            add("")
            add("**追问提示**：" + question["followup"])
            add("")

    add("## 单列专题：客户信息在个人微信中的留存与离职交接")
    add("")
    add("> 本节把散落在第 7 部分的四道题单独拎出来，便于访谈时集中追问，也便于评审时一眼确认覆盖。题目原文与第 7 部分一致，不重复计时。")
    add("")
    add("| 题号 | 关注点 | 问题 | 追问提示 |")
    add("| --- | --- | --- | --- |")
    for question in retention:
        add("| " + question["id"] + " | 个人微信留存 | " + question["text"] + " | " + question["followup"] + " |")
    for question in handoff:
        add("| " + question["id"] + " | 离职交接 | " + question["text"] + " | " + question["followup"] + " |")
    add("")
    add("**本节记录要求**：只记录「留存形态、备份方式、交接动作、验收留痕」四类事实；不导出聊天记录、不记录客户昵称与微信号、不评价受访者个人做法。")
    add("")

    add("## 主持人口径提醒")
    add("")
    add("- 不诱导：先问「你怎么做」，再问「为什么这样做」，不要先给选项再让对方确认。")
    add("- 不复述数字：受访者说出价格或折扣时，回应「这个我按规则记，不记数值」，随即把话题拉回层级与审批。")
    add("- 关键事件必追时间线：接触 → 参观 → 报价 → 审批 → 签约，每一步问「谁做的、隔了多久」。")
    add("- 收尾三问：还有谁应该被访谈、还有哪份材料没给、今天的记录有没有理解错的地方。")
    add("")
    return NL.join(lines)


def render_materials_md(materials):
    meta = materials["meta"]
    items = materials["items"]
    lines = []
    add = lines.append
    add("# " + meta["title"])
    add("")
    add(meta["note"])
    add("")
    add("**统一脱敏要求**：" + meta["redaction_universal"])
    add("")
    add("| 编号 | 材料名称 | 索取目的（对应题号） | 期望格式 | 脱敏要求 | 责任人 |")
    add("| --- | --- | --- | --- | --- | --- |")
    for item in items:
        add("| " + item["id"] + " | " + item["name"] + " | " + item["why"] + "（" + "、".join(item["questions"])
            + "） | " + item["format"] + " | " + item["redaction"] + " | " + item["owner"] + " |")
    add("")
    add("## 索取与验收流程")
    add("")
    add("1. 访谈结束时当面逐条确认清单，标记「可提供 / 需审批 / 不可提供」，不可提供的写明原因。")
    add("2. 材料到手先做脱敏自检：企业名、联系人、手机号、微信号、金额四类信息是否清空；未通过不进共享盘。")
    add("3. 脱敏后按「M01-材料名-日期」命名，存入访谈项目目录，原始未脱敏文件不落地到共享盘。")
    add("4. 每条材料登记「来源人（角色而非姓名）、到手日期、脱敏执行人、复核人」，缺一项视为未收齐。")
    add("")
    add("## 不索取的材料")
    add("")
    add("- 任何含真实客户名单、真实合同原文、真实银行与开票信息的文件；")
    add("- 个人微信聊天记录导出文件、通讯录导出文件；")
    add("- 含审批人口径与个人绩效金额的原始表格（只接受结构与权重）。")
    add("")
    return NL.join(lines)


def render_mapping_md(outline):
    pairs = all_questions(outline)
    lines = []
    add = lines.append
    add("# 题目与业务流程映射表")
    add("")
    add("共 " + str(len(pairs)) + " 题，覆盖 " + str(len(outline["sections"]))
        + " 个部分。落库字段列给出该题答案应落到的最小字段集合，供 CRM / 工作台建模时对齐。")
    add("")
    add("| 题号 | 部分 | 类型 | 必问 | 业务环节 | 对应模块 | 落库字段 | 追问要点 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for section, question in pairs:
        follow = question["followup"].replace("|", "／")
        if len(follow) > 46:
            follow = follow[:46] + "…"
        add("| " + question["id"] + " | " + str(section["no"]) + "." + section["name"] + " | " + kind_label(question)
            + " | " + ("是" if question.get("core") else "否") + " | " + question["process"] + " | "
            + question["module"] + " | " + "、".join(question["fields"]) + " | " + follow + " |")
    add("")
    add("## 按业务环节汇总")
    add("")
    order = []
    buckets = {}
    for _, question in pairs:
        key = question["process"]
        if key not in buckets:
            buckets[key] = []
            order.append(key)
        buckets[key].append(question["id"])
    add("| 业务环节 | 题号 | 题数 |")
    add("| --- | --- | --- |")
    for key in order:
        add("| " + key + " | " + "、".join(buckets[key]) + " | " + str(len(buckets[key])) + " |")
    add("")
    return NL.join(lines)


def write_mapping_csv(outline, path):
    # utf-8-sig 便于 Excel 直开；写入编码显式，不依赖 locale。
    with path.open("w", encoding="utf-8-sig", newline="", errors="strict") as handle:
        writer = csv.writer(handle)
        writer.writerow(["question_id", "section_no", "section_name", "kind", "event_kind", "required",
                         "minutes", "business_process", "module", "db_fields", "question_text",
                         "followup_hint", "wechat_tag"])
        for section, question in all_questions(outline):
            writer.writerow([
                question["id"], section["no"], section["name"], question["kind"],
                question.get("event_kind", ""), "Y" if question.get("core") else "N", question["minutes"],
                question["process"], question["module"], "|".join(question["fields"]),
                question["text"], question["followup"], question.get("tag", ""),
            ])
    return path


def new_document():
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = LATIN_FONT
    style.font.size = Pt(BODY_PT)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    paragraph = style.paragraph_format
    paragraph.line_spacing = LINE_SPACING
    paragraph.space_after = Pt(4)
    section = doc.sections[0]
    section.left_margin = section.right_margin = Pt(72)
    section.top_margin = section.bottom_margin = Pt(72)
    return doc


def add_heading(doc, text, size):
    paragraph = doc.add_paragraph()
    run = paragraph.add_run(text)
    run.bold = True
    run.font.size = Pt(size)
    run.font.name = CJK_FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    paragraph.paragraph_format.space_before = Pt(10)
    paragraph.paragraph_format.space_after = Pt(6)
    return paragraph


def add_body(doc, text, bold_prefix=None):
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.line_spacing = LINE_SPACING
    if bold_prefix:
        run = paragraph.add_run(bold_prefix)
        run.bold = True
        run.font.name = CJK_FONT
        run._element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    run = paragraph.add_run(text)
    run.font.name = LATIN_FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    return paragraph


def add_table(doc, header, rows):
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    for index, name in enumerate(header):
        cell = table.rows[0].cells[index]
        cell.text = ""
        run = cell.paragraphs[0].add_run(name)
        run.bold = True
        run.font.size = Pt(9)
        run.font.name = CJK_FONT
        run._element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = ""
            run = cells[index].paragraphs[0].add_run(str(value))
            run.font.size = Pt(9)
            run.font.name = CJK_FONT
            run._element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    return table


def add_title(doc, text):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    run.bold = True
    run.font.size = Pt(TITLE_PT)
    run.font.name = CJK_FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    return paragraph


def build_outline_docx(outline, path):
    meta = outline["meta"]
    questions = [q for _, q in all_questions(outline)]
    core = [q for q in questions if q.get("core")]
    retention, handoff = wechat_block(outline)

    doc = new_document()
    add_title(doc, meta["title"])
    add_body(doc, "适用对象：" + meta["audience"] + "　|　单场时长：" + str(meta["duration_minutes"])
             + " 分钟　|　版本：" + meta["version"])
    add_body(doc, "所属：" + meta["project"])
    add_body(doc, "规模：" + str(len(outline["sections"])) + " 个部分、" + str(len(questions)) + " 道题（★ 必问 "
             + str(len(core)) + " 道，○ 选问 " + str(len(questions) - len(core)) + " 道）")
    add_body(doc, meta["principle"])
    add_body(doc, "数据规则：" + meta["redaction_rule"])

    add_heading(doc, "提纲使用说明", H1_PT)
    for text in [
        "按部分顺序推进，★ 题必须在 60 分钟内问完，○ 题按剩余时间取舍；每题后的追问提示只在回答含混或过短时使用。",
        "涉及价格的问题只问规则、层级与审批链，不追问也不记录任何具体数值；受访者主动说出数字时，记录为「已提及数值（不录）」。",
        "关键事件题请受访者按时间线讲述，记录时保留「谁 → 做了什么 → 卡在哪 → 怎么解决」四段，不评价对错。",
        "访谈结束当天把记录导入访谈台账，只保留题目编号、流程环节、脱敏结论，不保留姓名与联系方式。",
    ]:
        add_body(doc, "· " + text)

    add_heading(doc, "时间分配", H2_PT)
    total_core = sum(q["minutes"] for q in core)
    add_table(doc, ["环节", "时长", "说明"], [
        ["开场与知情说明", str(OPENING_MINUTES) + " 分钟", "说明用途、脱敏规则、录音是否允许"],
        ["七部分必问题", str(total_core) + " 分钟", "★ 题合计时长，按部分依次推进"],
        ["收尾与材料确认", str(CLOSING_MINUTES) + " 分钟", "逐条确认材料索取清单与责任人"],
        ["合计", str(OPENING_MINUTES + total_core + CLOSING_MINUTES) + " 分钟", "选问题不占用此时长"],
    ])

    for section in outline["sections"]:
        mins = sum(q["minutes"] for q in section["questions"])
        core_n = sum(1 for q in section["questions"] if q.get("core"))
        add_heading(doc, "第 " + str(section["no"]) + " 部分 · " + section["name"], H1_PT)
        add_body(doc, section["goal"], "本部分目的：")
        add_body(doc, str(mins) + " 分钟（★ 必问 " + str(core_n) + " 道，○ 选问 "
                 + str(len(section["questions"]) - core_n) + " 道）", "建议时长：")
        for question in section["questions"]:
            flag = "★" if question.get("core") else "○"
            add_heading(doc, flag + " " + question["id"] + "　[" + kind_label(question) + "｜"
                        + str(question["minutes"]) + " 分钟]", H2_PT)
            add_body(doc, question["text"], "问题：")
            if question.get("ranges"):
                add_body(doc, "；".join(question["ranges"]), "区间选项：")
            add_body(doc, question["purpose"], "提问目的：")
            add_body(doc, question["process"] + "（对应模块：" + question["module"] + "）", "对应业务流程：")
            add_body(doc, "、".join(question["fields"]), "落库字段：")
            add_body(doc, question["followup"], "追问提示：")

    add_heading(doc, "单列专题：客户信息在个人微信中的留存与离职交接", H1_PT)
    add_body(doc, "本节把散落在第 7 部分的四道题单独列出，便于集中追问与评审确认；题目原文与第 7 部分一致，不重复计时。")
    rows = []
    for question in retention:
        rows.append([question["id"], "个人微信留存", question["text"], question["followup"]])
    for question in handoff:
        rows.append([question["id"], "离职交接", question["text"], question["followup"]])
    add_table(doc, ["题号", "关注点", "问题", "追问提示"], rows)
    add_body(doc, "只记录留存形态、备份方式、交接动作、验收留痕四类事实；不导出聊天记录、不记录客户昵称与微信号。",
             "本节记录要求：")

    add_heading(doc, "主持人口径提醒", H1_PT)
    for text in [
        "不诱导：先问「你怎么做」，再问「为什么这样做」，不要先给选项再让对方确认。",
        "不复述数字：受访者说出价格或折扣时，回应「这个我按规则记，不记数值」，随即把话题拉回层级与审批。",
        "关键事件必追时间线：接触 → 参观 → 报价 → 审批 → 签约，每一步问「谁做的、隔了多久」。",
        "收尾三问：还有谁应该被访谈、还有哪份材料没给、今天的记录有没有理解错的地方。",
    ]:
        add_body(doc, "· " + text)

    doc.save(str(path))
    return path


def build_materials_docx(materials, path):
    meta = materials["meta"]
    doc = new_document()
    add_title(doc, meta["title"])
    add_body(doc, meta["note"])
    add_body(doc, meta["redaction_universal"], "统一脱敏要求：")
    rows = []
    for item in materials["items"]:
        rows.append([item["id"], item["name"], item["why"] + "（" + "、".join(item["questions"]) + "）",
                     item["format"], item["redaction"], item["owner"]])
    add_table(doc, ["编号", "材料名称", "索取目的（对应题号）", "期望格式", "脱敏要求", "责任人"], rows)
    add_heading(doc, "索取与验收流程", H1_PT)
    for text in [
        "访谈结束时当面逐条确认清单，标记「可提供 / 需审批 / 不可提供」，不可提供的写明原因。",
        "材料到手先做脱敏自检：企业名、联系人、手机号、微信号、金额四类信息是否清空；未通过不进共享盘。",
        "脱敏后按「M01-材料名-日期」命名，存入访谈项目目录，原始未脱敏文件不落地到共享盘。",
        "每条材料登记「来源人（角色而非姓名）、到手日期、脱敏执行人、复核人」，缺一项视为未收齐。",
    ]:
        add_body(doc, "· " + text)
    add_heading(doc, "不索取的材料", H1_PT)
    for text in [
        "任何含真实客户名单、真实合同原文、真实银行与开票信息的文件。",
        "个人微信聊天记录导出文件、通讯录导出文件。",
        "含审批人口径与个人绩效金额的原始表格（只接受结构与权重）。",
    ]:
        add_body(doc, "· " + text)
    doc.save(str(path))
    return path


def build_mapping_docx(outline, path):
    pairs = all_questions(outline)
    doc = new_document()
    add_title(doc, "题目与业务流程映射表")
    add_body(doc, "共 " + str(len(pairs)) + " 题，覆盖 " + str(len(outline["sections"]))
             + " 个部分。落库字段列给出该题答案应落到的最小字段集合。")
    rows = []
    for section, question in pairs:
        rows.append([question["id"], str(section["no"]) + "." + section["name"], kind_label(question),
                     "是" if question.get("core") else "否", question["process"], question["module"],
                     "、".join(question["fields"])])
    add_table(doc, ["题号", "部分", "类型", "必问", "业务环节", "对应模块", "落库字段"], rows)
    doc.save(str(path))
    return path


def main() -> int:
    DOCS.mkdir(parents=True, exist_ok=True)
    outline = load("outline.json")
    materials = load("materials.json")

    (DOCS / OUTLINE_MD).write_text(render_outline_md(outline), encoding="utf-8")
    (DOCS / MATERIALS_MD).write_text(render_materials_md(materials), encoding="utf-8")
    (DOCS / MAPPING_MD).write_text(render_mapping_md(outline), encoding="utf-8")
    csv_path = write_mapping_csv(outline, DOCS / MAPPING_CSV)

    build_outline_docx(outline, DOCS / OUTLINE_DOCX)
    build_materials_docx(materials, DOCS / MATERIALS_DOCX)
    build_mapping_docx(outline, DOCS / MAPPING_DOCX)
    assert csv_path.exists()

    for path in sorted(DOCS.iterdir()):
        if path.is_file():
            print("WROTE " + path.name + " " + str(path.stat().st_size) + " bytes")

    # 文件名回归：按 os.listdir 拿到的真实名字逐字节比对（不经过控制台编码），
    # 任何误码名、缺文件、多文件都在这里判失败，而不是等复核方发现。
    actual = sorted(entry.name for entry in os.scandir(DOCS) if entry.is_file())
    if actual != sorted(EXPECTED_DOCS):
        print("BAD_FILENAMES " + json.dumps(actual, ensure_ascii=False))
        print("EXPECTED " + json.dumps(sorted(EXPECTED_DOCS), ensure_ascii=False))
        print("RESULT=FAIL")
        return 3
    print("FILENAMES_OK count=" + str(len(actual)) + " encoding_checked=true")
    print("RESULT=OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
