#!/usr/bin/env python3
"""skill 觸發測試：一句話丟給配方 P，看 Claude 有沒有叫用指定的 skill。

做法：建一個暫存專案，把 --skill 指定的 skill 目錄複製到 <專案>/.claude/skills/<name>/，
把 --files 指定的檔案複製到專案根目錄；對 --prompts 裡每一句話、每一組 --tools 各跑一次
（配方 P：--setting-sources project --strict-mcp-config --no-session-persistence，輸出 stream-json），
從 stream-json 裡找 name == "Skill" 的工具呼叫，記錄叫用了哪個 skill。

用法（在 lab/ 底下）：
  Ch 0：uv run python scripts/skill_trigger.py --skill data/demo_skill/demo-feedback-mini \
          --files data/demo_skill/fb.csv --prompts data/demo_skill/prompts.jsonl \
          --tools "Read,Skill" --tools "Read" --out runs/ch00_skill_trigger
prompts 每行：{"id": "T01", "text": "…", "expect_skill": true}
  可選欄位 "skill": "pm-prd"：專案裡同時放了好幾個 skill 時，指定這一句的目標 skill；
  有這個欄位時 triggered 只看目標 skill 有沒有被叫用（叫到別的 skill 不算觸發，記在 other_skills），
  沒有這個欄位時照舊：叫用了任何一個 --skill 都算觸發。
  Ch 21：三個 skill 一起放進專案（--skill 給三次），每個 skill 一份 prompts，各用一個 --out：
    uv run python scripts/skill_trigger.py --skill skills/pm-feedback-synthesis --skill skills/pm-prd \
      --skill skills/pm-eval --files data/feedback/deid/batch1.csv \
      --prompts data/skill_prompts/pm-prd.jsonl --tools "Read,Skill" --out runs/my_trigger/pm-prd
    作者的結果在 runs/ch21_trigger/<skill>/。自己跑請用新的 --out：對已經存在的目錄重跑雖然不會呼叫模型，
    卻會用「今天的日期」與「現在的 SKILL.md 的 sha」改寫 results.jsonl 與 MANIFEST.json，
    而 runs/ch21_trigger 測的是 pm-feedback-synthesis 1.0.0（現在的 SKILL.md 已經是 1.1.0）。
已經跑過的（raw 檔存在）不重跑（凍結原則）。raw 檔以 id 為名，同一個 --out 底下的 id 不能重複。
"""
import argparse
import datetime as dt
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

LAB = pathlib.Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill", required=True, action="append", help="skill 目錄（可給多個）")
    ap.add_argument("--files", action="append", default=[])
    ap.add_argument("--prompts", required=True)
    ap.add_argument("--tools", action="append", required=True)
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--max-turns", type=int, default=6)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    proj = pathlib.Path(tempfile.mkdtemp(prefix="skill_trigger_"))
    names = []
    for s in a.skill:
        src = LAB / s
        shutil.copytree(src, proj / ".claude" / "skills" / src.name)
        names.append(src.name)
    for f in a.files:
        shutil.copy(LAB / f, proj / pathlib.Path(f).name)
    prompts = [json.loads(l) for l in (LAB / a.prompts).read_text(encoding="utf-8").splitlines() if l.strip()]
    out = LAB / a.out
    (out / "raw").mkdir(parents=True, exist_ok=True)
    rows = []
    for tools in a.tools:
        tag = tools.replace(",", "+") or "none"
        for p in prompts:
            f = out / "raw" / f"{p['id']}__{tag}.jsonl"
            if not f.exists():
                cmd = ["claude", "-p", p["text"], "--model", a.model, "--setting-sources", "project",
                       "--strict-mcp-config", "--no-session-persistence", "--max-turns", str(a.max_turns),
                       "--output-format", "stream-json", "--verbose", "--tools", tools]
                r = subprocess.run(cmd, cwd=proj, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600)
                f.write_text(r.stdout, encoding="utf-8")
            used, final, cost, turns, tool_calls = [], "", None, None, []
            for line in f.read_text(encoding="utf-8").splitlines():
                try:
                    d = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if d.get("type") == "assistant":
                    for c in d["message"].get("content", []):
                        if c.get("type") == "tool_use":
                            tool_calls.append(c["name"])
                            if c["name"] == "Skill":
                                used.append(c["input"].get("skill") or c["input"].get("command"))
                if d.get("type") == "result":
                    final, cost, turns = d.get("result") or "", d.get("total_cost_usd"), d.get("num_turns")
            target = p.get("skill")
            hit = (target in used) if target else any(u in names for u in used)
            row = {"id": p["id"], "tools": tools, "text": p["text"], "expect_skill": p.get("expect_skill")}
            if target:
                row["skill"] = target
                row["other_skills"] = [u for u in used if u != target]
            rows.append({**row, "skill_called": used, "triggered": hit,
                         "correct": (hit == p["expect_skill"]) if p.get("expect_skill") is not None else None,
                         "tool_calls": tool_calls, "num_turns": turns, "cost_usd": cost,
                         "marker_in_output": any(f"SKILL-USED: {n}" in final for n in names)})
    (out / "results.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    cli = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
    def sha(path: pathlib.Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    inputs = {str(pathlib.Path(s) / "SKILL.md"): sha(LAB / s / "SKILL.md") for s in a.skill}
    inputs.update({f: sha(LAB / f) for f in [*a.files, a.prompts]})
    man = {"run": a.out, "created": dt.date.today().isoformat(), "model": a.model, "claude_cli": cli,
           "skills": a.skill, "files": a.files, "prompts": a.prompts, "tools_variants": a.tools,
           "command": "uv run python scripts/skill_trigger.py " + " ".join(
               f'"{x}"' if ("," in x or " " in x) else x for x in sys.argv[1:]),
           "max_turns": a.max_turns, "input_sha256": inputs,
           "recipe": "P (--setting-sources project --strict-mcp-config --no-session-persistence, stream-json)", "n": len(rows)}
    (out / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'id':5} {'tools':28} {'expect':6} {'triggered':9} {'skill_called':24} tool_calls")
    for r in rows:
        print(f"{r['id']:5} {r['tools']:28} {str(r['expect_skill']):6} {str(r['triggered']):9} "
              f"{','.join(map(str, r['skill_called'])) or '-':24} {','.join(r['tool_calls'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
