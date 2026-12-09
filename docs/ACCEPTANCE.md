# 验收标准（原文照录）与本仓库的对应

本文件照录工单 #3026 的四条 acceptance_criteria，并给出每条在本仓库中的落地位置与机器证据。原文之外不添加解释性承诺。

## AC1

> 提纲 28–38 题，分 7 个部分，每题标注提问目的、对应业务流程与追问提示

- 落地：`data/outline.json` 中 36 题分布在 7 个部分（岗位概况、线索获取与登记、跟进节奏、参观接待、报价与审批、签约与交接、数据与工具）；每题含 `purpose`（提问目的）、`process`（对应业务流程）、`followup`（追问提示），另有 `module`、`fields`、`minutes`、`kind`。
- 渲染：`docs/01-招商岗位访谈提纲.md` / `.docx`。
- 证据：`reports/ac1.log`，行首为 `[AC1] PASS questions=36 range=28-38 sections=7 named=7 fields_complete=36/36`。

## AC2

> 至少 3 道关键事件题，覆盖赢单、丢单、报价审批受阻三种经历

- 落地：Q30（赢单）、Q14（丢单）、Q25（报价审批受阻），`kind=event`，`event_kind` 分别取 `win` / `lose` / `price_block`；三题的追问都要求按时间线复述。
- 证据：`reports/ac2.log`，行首为 `[AC2] PASS event_questions=3 ... covered=win,lose,price_block/win,lose,price_block`。

## AC3

> 单列 2 道以上题目询问客户信息在个人微信中的留存与离职交接方式

- 落地：Q33、Q34 问留存（`wechat_retention`），Q35、Q36 问交接（`wechat_handoff`），四题同在第 7 部分，并在提纲末尾以「单列专题：客户信息在个人微信中的留存与离职交接」独立成块重复列出。
- 证据：`reports/ac3.log`，行首为 `[AC3] PASS wechat_questions=4 retention=2 handoff=2 same_section=true standalone_block=True`（`standalone_block` 由脚本回读生成的 Markdown 判定，不靠自报）。

## AC4

> 提纲中不出现具体价格或折扣数值

- 落地：题目正文、提问目的、追问提示、区间选项全部不写阿拉伯数字（`validate_outline.py` 的 `DIGITS` 检查）；另有 7 条价格/折扣形态正则（元、万元、¥、折、%、币种代码、单价）二次扫描；第 5 部分只问价格政策的载体、折扣权限层级、特殊条款审批链与报价单版本，不追问数值。
- 证据：`reports/ac4.log`，行首为 `[AC4] PASS price_numbers=0 scanned_fields=140 banned_digits_in_prose=true`。
- 反向对照：`tests/test_outline_ac.py::test_validator_detects_price_number` 注入「每平 5 元」后校验脚本 EXIT=4 且输出 `[AC4] FAIL`，证明该检查会变红。

## 需求点名的其他交付要求

| 要求 | 落地 |
| --- | --- |
| 时长 60 分钟 | 提纲时间分配表：开场 2 + 必问题 55 + 收尾 3 = 60 |
| ≥5 道量化题（区间选项） | Q02、Q04、Q06、Q11、Q18、Q24、Q29、Q33 共 8 道，每题四档区间 |
| 材料索取清单（线索表、报价单模板、交接清单等，均需脱敏） | `docs/02-材料索取清单.md` / `.docx`，12 条，每条写明脱敏要求、责任人、对应题号 |
| 题目与业务流程映射表 | `docs/03-题目与业务流程映射表.md` / `.csv` / `.docx` |
| 只用虚构数据、不出现客户名称 | 全仓库无真实企业/个人信息；`validate_outline.py` 的 HYG 检查扫描手机号、邮箱、企业名后缀与占位词 |
