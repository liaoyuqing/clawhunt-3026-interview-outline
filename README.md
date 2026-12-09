# 招商岗位访谈提纲：线索、参观、报价到签约

工单 #3026（阶段：Stage i 蓝图与命名 · 模块：调研与访谈工具）的交付工程。本仓库产出**面向招商业务员的 60 分钟半结构化访谈提纲**、**材料索取清单**、**题目与业务流程映射表**，并附带一套把四条验收标准（AC）变成机器可判定结果的校验脚本与 pytest 用例。

- 提纲：7 个部分、36 道题（★ 必问 25 道合计 55 分钟，○ 选问 11 道）
- 量化题 8 道（全部给区间选项）、关键事件题 3 道（赢单 / 丢单 / 报价审批受阻）
- 单列专题：客户信息在个人微信中的留存与离职交接（4 道题独立成块）
- 全文不出现任何具体价格或折扣数值：题目正文、提问目的、追问提示一律禁用阿拉伯数字

## 目录

| 路径 | 内容 |
| --- | --- |
| `data/outline.json` | 提纲唯一数据源：7 部分 × 36 题，含提问目的、业务流程、模块、落库字段、追问提示 |
| `data/materials.json` | 材料索取清单数据源：12 条，每条含脱敏要求、责任人、对应题号 |
| `scripts/build_docs.py` | 由数据源渲染 Markdown / Word(.docx) / CSV（python-docx，字体与行距固定） |
| `scripts/validate_outline.py` | 按 AC1–AC4 逐条校验，打印 `[AC1] PASS ...` 机器行，写 `reports/ac1.log`…`ac4.log` 与 `reports/summary.json` |
| `tests/test_outline_ac.py` | pytest：每条 AC 独立断言 + 两个反向对照（注入价格数字、删到 26 题必须变红）+ 文件名 UTF-8 回归 |
| `docs/01-招商岗位访谈提纲.md` / `.docx` | 交付物 1：访谈提纲 |
| `docs/02-材料索取清单.md` / `.docx` | 交付物 2：材料索取清单 |
| `docs/03-题目与业务流程映射表.md` / `.csv` / `.docx` | 交付物 3：题目 × 流程 × 模块 × 落库字段 |
| `reports/` | 逐条 AC 日志与 `summary.json`（AC → 命令 → 输出 → 结论） |

## 环境

- Python 3.11+
- 依赖：`python-docx`（写 Word）、`pytest`（跑用例）；`scripts/validate_outline.py` 只用标准库
- 无网络调用、无外部账号、无密钥；不引入任何第三方数据 SDK
- **需要 UTF-8 环境**：文档由 `scripts/build_docs.py` 生成，脚本里读写 JSON / CSV / Markdown 全部显式 `encoding="utf-8"`，交付物文件名写死为常量，并在 `main()` 末尾用 `os.scandir` 按真实字节回归比对（打印 `FILENAMES_OK`）。若把文件拷到 GBK 默认编码的控制台里再转存，文件名可能被双重编码成乱码（`01-鎷涘晢宀椾綅…`），此时重跑一次生成脚本即可恢复。解包 tarball 若出现乱码名，用 `tar --options hdrcharset=UTF-8 -xzf …` 重新解包。

安装：

```powershell
python -m pip install -r requirements.txt
```

## 复现步骤

```powershell
python scripts/build_docs.py          # 渲染 docs/：md + docx + csv
python scripts/validate_outline.py    # 校验 AC1-AC4，写 reports/
python -m pytest -q                   # 跑断言与反向对照
```

预期输出（本机实测，见 `reports/`）：

```text
[AC1] PASS questions=36 range=28-38 sections=7 named=7 fields_complete=36/36 kinds={"event": 3, "normal": 25, "quant": 8}
[AC2] PASS event_questions=3 kinds=lose,price_block,win covered=win,lose,price_block/win,lose,price_block
[AC3] PASS wechat_questions=4 retention=2 handoff=2 same_section=true standalone_block=True
[AC4] PASS price_numbers=0 scanned_fields=140 banned_digits_in_prose=true
[HYG] PASS scanned=85 pii=0 placeholders=0
[MAT] PASS items=12 redacted=12
[NAME] PASS docs_files=8 expected=8 utf8_strict=true
[SUMMARY] PASS checks=7 failed=0
```

## 验收标准 → 产物 → 证据

| AC | 要求 | 落地做法 | 机器证据 |
| --- | --- | --- | --- |
| AC1 | 28–38 题、7 部分、每题标注提问目的/对应业务流程/追问提示 | `data/outline.json` 36 题拆 7 部分；每题 6 个必填字段在 `validate_outline.py` 的 AC1 检查里硬校验 | `reports/ac1.log`：`fields_complete=36/36` |
| AC2 | ≥3 关键事件题，覆盖赢单/丢单/报价审批受阻 | Q30(win) / Q14(lose) / Q25(price_block)，追问强制按时间线 | `reports/ac2.log`：`covered=win,lose,price_block` |
| AC3 | 单列 ≥2 题问个人微信留存与离职交接 | Q33、Q34（留存）+ Q35、Q36（交接），第 7 部分内集中，并在提纲末尾单独成块 | `reports/ac3.log`：`retention=2 handoff=2 standalone_block=True` |
| AC4 | 不出现具体价格或折扣数值 | 题目/目的/追问正文禁用阿拉伯数字 + 7 条价格模式扫描 + 反向对照用例 | `reports/ac4.log`：`price_numbers=0 scanned_fields=140` |

## 反向对照（证明检查会变红）

`tests/test_outline_ac.py::test_validator_detects_price_number` 往报价部分注入「每平 5 元」，断言校验脚本 EXIT=4 且输出 `[AC4] FAIL`；`test_validator_detects_question_shortfall` 把题数删到 26（低于下限 28），断言 `[AC1] FAIL`。两条都通过，说明绿灯不是因为检查太松。

## 交付边界与说明

- 全部数据为虚构示例，不含任何真实企业、个人信息；文档内不出现客户名称。
- 访谈提纲是「提问脚本」，不含真实访谈记录；`data/` 里只有题目与字段设计。
- 本工程不连接任何后端系统；「落库字段」是建议字段名（`lead.source_code` 这类），用于与 CRM / 工作台建模对齐，落地时以实际数据模型为准。
- 配置与密钥：本工程不需要，也不读取任何环境变量。

## 与后续工单的对接点

| 对接点 | 说明 |
| --- | --- |
| 线索池（线索登记/查重/分配） | 提纲 Q05–Q10 的答案直接产出线索字段与查重规则；映射表 `db_fields` 列给出候选字段名 |
| 审批流（折扣/特殊条款） | Q21、Q22、Q25 只收层级与卡点，用于节点与超时建模 |
| 会员交接 | Q28、Q35、Q36 产出交接清单与验收留痕的字段需求 |
| 报表与驾驶舱 | Q18、Q31 的区间答案作为转化基准的初始对照值 |

字段名仅为约定建议，若与中台数据模型冲突，以数据模型为准并同步更新 `data/outline.json` 的 `fields` 后再跑一次校验。
