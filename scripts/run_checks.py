#!/usr/bin/env python
"""Run every check for work item #3026 and persist real logs under reports/.

Each log is self-describing so a reviewer can re-run one command and compare:

    COMMAND=<exact command line>
    <stdout of the command>
    EXIT=<real process exit code>

    reports/ac1.log .. ac4.log   one file per acceptance criterion
    reports/hyg.log              PII / placeholder scan (extra guard rail)
    reports/mat.log              material-list completeness
    reports/name.log             docs/ filename regression (UTF-8, no mojibake)
    reports/pytest.log           full pytest run (26 tests)
    reports/build.log            doc rendering (md/docx/csv sizes)
    reports/summary.json         AC -> command -> output -> verdict table
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
PY = sys.executable
# 日志里只写可复现的相对命令，避免把本机解释器绝对路径写进仓库
DISPLAY_PY = "python"


# 子进程的 stdout 一旦被管道接走，Windows 会按 cp936 编码，中文文件名就会变成
# 乱码字节。这里强制子进程用 UTF-8 输出，父进程也按 UTF-8 解码，两端编码必须一致。
CHILD_ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")


def run(args, cwd=ROOT):
    # encoding 显式指定：Windows 默认 GBK 会把中文输出解成乱码甚至抛 UnicodeDecodeError
    proc = subprocess.run(args, cwd=str(cwd), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=CHILD_ENV)
    return proc.returncode, proc.stdout, proc.stderr


def scrub(text: str) -> str:
    """把本机绝对路径替换成相对写法，日志进公开仓库时不泄漏目录结构。"""
    return text.replace(str(ROOT), ".").replace(str(ROOT).replace(chr(92), "/"), ".")


def log(path: Path, command: str, code: int, out: str, err: str, note: str = ""):
    body = [f"COMMAND={command}"]
    if note:
        body.append(f"NOTE={note}")
    body.append(scrub(out).rstrip())
    if err.strip():
        body.append("STDERR:")
        body.append(scrub(err).rstrip())
    body.append(f"EXIT={code}")
    body.append(f"RESULT={'PASS' if code == 0 else 'FAIL'}")
    path.write_text("\n".join(body) + "\n", encoding="utf-8")
    return code


def main() -> int:
    # 控制台本身可能是 GBK：这里放宽成 UTF-8，避免打印中文文件名时抛 UnicodeEncodeError
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    REPORTS.mkdir(parents=True, exist_ok=True)
    summary = {"pid": 3026, "checks": []}

    build_cmd = f"{DISPLAY_PY} scripts/build_docs.py"
    code, out, err = run([PY, "scripts/build_docs.py"])
    log(REPORTS / "build.log", build_cmd, code, out, err, "渲染 docs/：md + docx + csv")
    summary["checks"].append({"ac": "deliverables", "command": build_cmd, "exit": code,
                              "output": out.strip().splitlines()[:8], "ok": code == 0})

    val_cmd = f"{DISPLAY_PY} scripts/validate_outline.py"
    val_code, val_out, val_err = run([PY, "scripts/validate_outline.py"])
    (REPORTS / "validate.log").write_text(
        "\n".join([f"COMMAND={val_cmd}", scrub(val_out).rstrip(), f"EXIT={val_code}",
                   f"RESULT={'PASS' if val_code == 0 else 'FAIL'}"]) + "\n", encoding="utf-8")

    # validator already wrote ac1..ac4 logs; rewrite them with the command line attached
    for name in ("ac1", "ac2", "ac3", "ac4", "hyg", "mat", "name"):
        path = REPORTS / f"{name}.log"
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        lines = text.rstrip().splitlines()
        payload = "\n".join([f"COMMAND={val_cmd}", *lines, f"VALIDATOR_EXIT={val_code}"])
        path.write_text(payload + "\n", encoding="utf-8")

    pytest_cmd = f"{DISPLAY_PY} -m pytest -v"
    pt_code, pt_out, pt_err = run([PY, "-m", "pytest", "-v"])
    log(REPORTS / "pytest.log", pytest_cmd, pt_code, pt_out, pt_err,
        "26 条用例：AC1-AC4 + 文件名 UTF-8 回归 + 2 条反向对照")

    for name in ("ac1", "ac2", "ac3", "ac4", "name"):
        text = (REPORTS / f"{name}.log").read_text(encoding="utf-8")
        head = text.splitlines()[1] if len(text.splitlines()) > 1 else ""
        summary["checks"].append({
            "ac": name.upper(),
            "command": val_cmd,
            "exit": val_code,
            "output": [line for line in text.splitlines() if line.startswith(f"[{name.upper()}]")],
            "log": f"reports/{name}.log",
            "ok": f"[{name.upper()}] PASS" in text,
        })

    summary["pytest"] = {"command": pytest_cmd, "exit": pt_code,
                         "tail": [scrub(line) for line in pt_out.strip().splitlines()[-2:]], "log": "reports/pytest.log"}

    docs = ROOT / "docs"
    summary["artifacts"] = {p.name: p.stat().st_size for p in sorted(docs.iterdir()) if p.is_file()}

    (REPORTS / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")

    total = sum(1 for c in summary["checks"] if c["ok"])
    print(f"[CHECKS] build={code} validator={val_code} pytest={pt_code} passed={total}/{len(summary['checks'])}")
    for item in summary["checks"]:
        print(f"  {item['ac']:12s} exit={item['exit']} ok={item['ok']} {' '.join(item['output'])[:110]}")
    print(f"[PYTEST] {pt_out.strip().splitlines()[-1]}")
    return 0 if (code == 0 and val_code == 0 and pt_code == 0) else 4


if __name__ == "__main__":
    raise SystemExit(main())
