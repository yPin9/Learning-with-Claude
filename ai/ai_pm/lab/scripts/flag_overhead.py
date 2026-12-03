#!/usr/bin/env python3
"""Ch 0：配方 F 的旗標拿掉了多少 Claude Code 自己注入的 context？

同一句話、同一份 system prompt 與 schema，用三種方式各呼叫一次（claude-haiku-5-5）：
  bare_empty_dir  沒有隔離旗標，在一個空目錄裡跑（會帶進你個人的設定、plugin、MCP、內建工具定義）
  bare_in_repo    沒有隔離旗標，在 repo 根目錄跑（再多帶進專案的 CLAUDE.md 與專案設定）
  recipe_f        配方 F 的完整旗標（scripts/run_feature.py 用的那組），在空目錄裡跑
比較 usage 的輸入 token（input + cache_creation + cache_read）、num_turns 與等值成本。

注意：沒有隔離旗標時注入多少，取決於「跑的人」自己的環境（裝了哪些 plugin、MCP server、個人 CLAUDE.md），
所以你重跑的 bare_* 數字會和作者的不同；recipe_f 的數字應該接近。

用法（在 lab/ 底下）：uv run python scripts/flag_overhead.py --out runs/ch00_flags
"""
import argparse
import datetime as dt
import json
import pathlib
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from run_feature import FLAGS, LAB, render_context, sha  # noqa: E402

REPO = LAB.parent.parent.parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--request-id", default="P01")
    a = ap.parse_args()

    prompt = LAB / "prompts/booking_v0.md"
    schema = (LAB / "schema/booking.schema.json").read_text(encoding="utf-8")
    cal = json.loads((LAB / "data/calendar.json").read_text(encoding="utf-8"))
    req = next(json.loads(l) for l in (LAB / "data/requests/poc_10.jsonl").read_text(encoding="utf-8").splitlines()
               if l.strip() and json.loads(l)["id"] == a.request_id)
    msg = render_context(cal) + req["text"]
    base = ["claude", "-p", msg, "--model", a.model, "--system-prompt", prompt.read_text(encoding="utf-8"),
            "--json-schema", schema]
    empty = pathlib.Path(tempfile.mkdtemp(prefix="flag_overhead_"))
    variants = [
        ("bare_empty_dir", base + ["--output-format", "json", "--no-session-persistence"], empty),
        ("bare_in_repo", base + ["--output-format", "json", "--no-session-persistence"], REPO),
        ("recipe_f", base + FLAGS, empty),
    ]
    out = LAB / a.out
    (out / "raw").mkdir(parents=True, exist_ok=True)
    rows = []
    for name, cmd, cwd in variants:
        f = out / "raw" / f"{name}.json"
        if not f.exists():  # 凍結：已經跑過的不重跑
            p = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
            f.write_text(p.stdout, encoding="utf-8")
        d = json.loads(f.read_text(encoding="utf-8"))
        u = d.get("usage") or {}
        parts = {k: u.get(k, 0) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")}
        rows.append({"variant": name, "cwd": "repo root" if cwd == REPO else "empty temp dir",
                     "flags": [x for x in cmd[3:] if x.startswith("--")],
                     "input_tokens_total": sum(parts.values()), **parts, "output_tokens": u.get("output_tokens"),
                     "num_turns": d.get("num_turns"), "cost_usd": d.get("total_cost_usd"),
                     "action": (d.get("structured_output") or {}).get("action"), "is_error": d.get("is_error")})
    (out / "results.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    cli = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
    man = {"run": a.out, "created": dt.date.today().isoformat(), "model": a.model, "claude_cli": cli,
           "prompt": "prompts/booking_v0.md", "prompt_sha": sha(prompt), "calendar": "data/calendar.json",
           "request": a.request_id, "n": len(rows),
           "note": "bare_* 的注入量取決於跑的人自己的環境（plugin、MCP、個人 CLAUDE.md），作者環境的數字不代表讀者的"}
    (out / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'variant':16} {'in_total':>8} {'input':>7} {'cache_w':>8} {'cache_r':>8} {'out':>5} {'turns':>5} {'cost_usd':>9}")
    for r in rows:
        print(f"{r['variant']:16} {r['input_tokens_total']:>8} {r['input_tokens']:>7} {r['cache_creation_input_tokens']:>8} "
              f"{r['cache_read_input_tokens']:>8} {r['output_tokens'] or 0:>5} {r['num_turns'] or 0:>5} {r['cost_usd'] or 0:>9.5f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
