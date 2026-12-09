# 工单 #3026 交付复核包（delivery-3026 自检）

## 1. 正文

- 路径：`E:\AI接单\Clawhunt-5\delivery\solutions\Halcyon\3026-v1.md`
- 字符数：7111（delivery-lint 实测，唯一约束 <10000，余量 2889）
- 行数：144
- delivery-lint：`node delivery-lint.mjs --text <正文> --require-github-url` → EXIT=0，风险项：无；仓库链接已含
- AC 记号：AC1 / AC2 / AC3 / AC4 四个

## 2. 仓库与 commit

- URL：https://github.com/liaoyuqing/clawhunt-3026-interview-outline
- 分支：main；commit：dfb098699cc461f5dd26d3bc806f7f374169c0f7
- 可见性：public；推送方式 rest（通道全程 GitHub 443 不通，走 REST 兜底）
- 匿名访问实测：队列 verifyAnon 通过（codeload tar.gz HEAD 200）；本地再次实测 `Invoke-WebRequest codeload.../tar.gz/refs/heads/main` 200，下载 174197 bytes，tar 列表 28 个 blob，未被要求登录
- 跟踪文件数：28（干净 clone 实测 `git ls-files` = 28）；REQUIREMENT.md 已确认未进仓库（`Test-Path REQUIREMENT.md` = False）

## 3. AC × 实际产物 × 证据

| AC | 需求原文要点 | 实际产物 | 机器证据（真实数字/退出码） |
| --- | --- | --- | --- |
| AC1 | 提纲 28–38 题、7 部分、每题标注提问目的/对应业务流程/追问提示 | `data/outline.json` 36 题 × 7 部分；`docs/01-招商岗位访谈提纲.md`(26550 B)/`.docx`(47362 B) | `reports/ac1.log`：`[AC1] PASS questions=36 range=28-38 sections=7 named=7 fields_complete=36/36 kinds={"event": 3, "normal": 25, "quant": 8}`，EXIT=0 |
| AC2 | ≥3 道关键事件题覆盖赢单/丢单/报价审批受阻 | Q14(lose)、Q25(price_block)、Q30(win) | `reports/ac2.log`：`[AC2] PASS event_questions=3 kinds=lose,price_block,win covered=win,lose,price_block/win,lose,price_block`，EXIT=0 |
| AC3 | 单列 ≥2 题问个人微信留存与离职交接 | Q33/Q34 留存、Q35/Q36 交接，第 7 部分集中 + 提纲末尾独立区块 | `reports/ac3.log`：`[AC3] PASS wechat_questions=4 retention=2 handoff=2 same_section=true standalone_block=True`，EXIT=0（standalone_block 由回读 md 判定） |
| AC4 | 提纲中不出现具体价格或折扣数值 | 正文/目的/追问/区间共 140 字段全禁阿拉伯数字 + 7 条价格正则 | `reports/ac4.log`：`[AC4] PASS price_numbers=0 scanned_fields=140 banned_digits_in_prose=true`，EXIT=0 |

附带自检：`[HYG] PASS scanned=85 pii=0 placeholders=0`、`[MAT] PASS items=12 redacted=12`、`[SUMMARY] PASS checks=6 failed=0`（`reports/validate.log`）。

## 4. 变更文件与 commit

单次 REST 提交 dfb0986，28 个文件：

- 数据源：`data/outline.json`、`data/materials.json`
- 渲染与校验：`scripts/build_docs.py`、`scripts/validate_outline.py`、`scripts/run_checks.py`
- 测试：`tests/test_outline_ac.py`（24 条）、`pytest.ini`
- 产物：`docs/01-…`、`docs/02-…`、`docs/03-…`（md/docx/csv 共 7 个）+ `docs/ACCEPTANCE.md`
- 证据：`reports/ac1..ac4.log`、`hyg.log`、`mat.log`、`build.log`、`pytest.log`、`validate.log`、`summary.json`
- 其它：`README.md`、`requirements.txt`、`.gitignore`

过程中修复并已随最后一次提交上线的问题：

1. `scripts/run_checks.py:32-35` 与 `tests/test_outline_ac.py:220/235/252` 的 `subprocess.run` 未指定编码，zh-CN 环境下按 GBK 解中文输出会抛 `UnicodeDecodeError: 'gbk' codec can't decode byte 0xab`，导致干净目录复跑时 2 条反向对照失败（pytest EXIT=1）。显式 `encoding="utf-8", errors="replace"` 后 24 passed。
2. README 里「Q05–Q010」改为「Q05–Q10」；反向对照描述由「删到 27 题」更正为「删到 26 题（低于下限 28）」。
3. 首轮推送把 `REQUIREMENT.md` 也带进了仓库（`.gitignore` 的解析要 `CLAWHUNT_HONOR_GITIGNORE=1` 才生效，第一次 enqueue 时未设）。已临时移出源目录后以 `--prune` 重推，当前仓库 28 文件，无 REQUIREMENT.md。

## 5. 实跑命令与真实输出（干净目录）

目录：`Clawhunt-5\tools\_tmp\3026-clean3\repo`（`git clone --depth 1` 后全新目录，HEAD=dfb0986，locale zh-CN，PYTHONIOENCODING 未设）

| 命令 | 真实 EXIT | 输出摘要 |
| --- | --- | --- |
| `python -V` | 0 | Python 3.11.9 |
| `python -m pip install -r requirements.txt` | 0 | python-docx 1.2.0、pytest 8.4.2 已满足 |
| `python scripts/build_docs.py` | 0 | WROTE 7 文件 + ACCEPTANCE.md，`RESULT=OK` |
| `python scripts/validate_outline.py` | 0 | AC1–AC4 + HYG + MAT 全 PASS，`[SUMMARY] PASS checks=6 failed=0` |
| `python -m pytest -q` | 0 | `24 passed in 0.51s` |

产物大小（干净目录实测）：01.md 26550 / 01.docx 47362 / 02.md 5110 / 02.docx 39863 / 03.md 9777 / 03.csv 11459 / 03.docx 38994 bytes。

## 6. assets.json

路径：`E:\AI接单\Clawhunt-5\delivery\work\3026\assets.json`

```json
{
  "github_repo_url": "https://github.com/liaoyuqing/clawhunt-3026-interview-outline",
  "branch": "main",
  "commit_sha": "dfb098699cc461f5dd26d3bc806f7f374169c0f7",
  "anon_read_ok": true,
  "assets_count": 6
}
```

assets[] 共 6 条（kind 均在白名单内、url 均为 https）：github_repo ×1、doc ×4（提纲 md/docx、材料清单 md、映射表 csv）、report ×1（reports/summary.json）。无 PR。

## 7. 已知缺口与风险

1. `docs/ACCEPTANCE.md`：仓库版 3392 bytes 与本地版 3349 bytes 的差异经逐行比对，仅为本机 LF 与仓库 CRLF 行尾不同（44 行内容逐行一致，无措辞差异）；`scripts/build_docs.py` 结尾会遍历 `docs/` 打印所有文件，因此 build 日志里也出现 `WROTE ACCEPTANCE.md`。
2. `.gitignore` 在默认 `CLAWHUNT_HONOR_GITIGNORE` 未设时不生效，若后续补推时又把 REQUIREMENT.md 放回源目录，需显式带 `--prune` 或设该环境变量。
3. GitHub 443 在本机长期不稳（clone 出现 3 次 `Failed to connect to github.com port 443` 后成功），仓库创建与推送全程依赖 REST 兜底；如需再次补推，队列可能需多次重试。
4. 提纲的 `fields` 是建议字段名（如 `lead.source_code`），非客户实际数据模型；正文已声明以客户模型为准。
5. 24 条用例覆盖 AC 判定与两条反向对照，但未覆盖 Word 版式保真（docx 仅校验存在与字节数），版式以 python-docx 固定字体/行距参数保证。
6. 本子代理未提交，未调 solution / orders / withdraw 接口；提交由主会话执行。
