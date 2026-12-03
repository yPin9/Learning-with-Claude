#!/usr/bin/env python3
"""Ch 0、Ch 21：配方 P 在 -p（非互動）下的權限行為。

-p 沒有人能按「允許」，所以權限規則決定 Claude 能不能寫檔、能不能跑腳本。同一個任務用三組旗標各跑一次：
  A  --tools "Read,Write"                                           → 寫檔被拒
  B  A ＋ --permission-mode acceptEdits                              → 寫得進檔案
  C  --tools "Read,Write,Bash" ＋ acceptEdits，要它跑 python3       → 被拒（acceptEdits 不放行一般指令）
  D  C ＋ --allowedTools "Bash(python3 *)"                           → 放行
每次在一個新的暫存目錄跑（claude-haiku-5-5，--setting-sources project --strict-mcp-config），記錄
permission_denials 與檔案有沒有真的產生。

用法（在 lab/ 底下）：uv run python scripts/permission_check.py --out runs/ch00_permissions
"""
import argparse
import datetime as dt
import json
import pathlib
import subprocess
import tempfile

LAB = pathlib.Path(__file__).resolve().parent.parent
BASE = ["--model", "claude-haiku-5-5", "--setting-sources", "project", "--strict-mcp-config",
        "--no-session-persistence", "--max-turns", "4", "--output-format", "json"]
CASES = [
    ("A_write_default", "用 Write 工具建立檔案 out.txt，內容是 hello。被拒就停下來回報，不要換方法。",
     ["--tools", "Read,Write"], "out.txt"),
    ("B_write_acceptEdits", "用 Write 工具建立檔案 out.txt，內容是 hello。被拒就停下來回報，不要換方法。",
     ["--tools", "Read,Write", "--permission-mode", "acceptEdits"], "out.txt"),
    ("C_python_acceptEdits", "用 Bash 執行 python3 -c \"open('out.txt','w').write('42')\"。被拒就停下來回報，不要換方法。",
     ["--tools", "Read,Write,Bash", "--permission-mode", "acceptEdits"], "out.txt"),
    ("D_python_allowed", "用 Bash 執行 python3 -c \"open('out.txt','w').write('42')\"。被拒就停下來回報，不要換方法。",
     ["--tools", "Read,Write,Bash", "--permission-mode", "acceptEdits", "--allowedTools", "Bash(python3 *)"], "out.txt"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = LAB / a.out
    (out / "raw").mkdir(parents=True, exist_ok=True)
    rows = []
    for name, task, flags, target in CASES:
        raw = out / "raw" / f"{name}.json"
        if raw.exists():  # 凍結
            rec = json.loads(raw.read_text(encoding="utf-8"))
        else:
            work = pathlib.Path(tempfile.mkdtemp(prefix="permcheck_"))
            cmd = ["claude", "-p", task, *BASE, *flags]
            p = subprocess.run(cmd, cwd=work, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
            d = json.loads(p.stdout)
            rec = {"command": ["claude", "-p", "<任務>", *BASE, *flags], "task": task, "file_created": (work / target).exists(),
                   "permission_denials": [{"tool": x.get("tool_name"), "input": x.get("tool_input")} for x in d.get("permission_denials", [])],
                   "result": d.get("result"), "num_turns": d.get("num_turns"), "cost_usd": d.get("total_cost_usd")}
            raw.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        rows.append({"case": name, "flags": " ".join(flags), "file_created": rec["file_created"],
                     "denied": [x["tool"] for x in rec["permission_denials"]]})
    (out / "results.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    cli = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
    (out / "MANIFEST.json").write_text(json.dumps({"run": a.out, "created": dt.date.today().isoformat(), "model": "claude-haiku-5-5",
                                                   "claude_cli": cli, "n": len(rows)}, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in rows:
        print(f"{r['case']:22} created={str(r['file_created']):5} denied={r['denied']}  flags: {r['flags']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
