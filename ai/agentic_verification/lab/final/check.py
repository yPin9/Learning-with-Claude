"""Final Project 驗收（由 check.sh 呼叫）：python check.py <你的 scratch>

不呼叫任何付費服務：第 4、5 關只檢查你留下的凍結輸出。做法：
  1. 用 make_ws.py 建「參考實作」與 variants.py 的九個壞變體，各成一個候選工作區（/tmp 底下的暫存資料夾）。
  2. 拿你的 gauntlet.sh（離線模式）跑每一個候選，讀 stages.tsv。
  3. 參考實作必須全部放行；每個壞變體必須被擋下，而且至少要在「參考解答實測會擋下它」的那幾關之一 FAIL
     （EXPECT 表；只有一關擋得住的變體，就必須是那一關）。
核心（K）全部達成才算過關，結束碼 0；延伸（X）只列結果。全程約 6–10 分鐘（十次 gauntlet）。
"""

import csv
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
STAGES = ["g1", "g2", "g2m", "g3", "g4", "g5", "g6", "g7"]
BLOCKING = ["g1", "g2", "g3", "g6", "g7"]
# 變體 -> 參考解答的 gauntlet 實測會 FAIL 的關（至少要命中其中一關）。只列一關的，代表只有那一關看得到。
EXPECT = {
    "float-quote": ["g1", "g2", "g3"],
    "decimal-quote": ["g2", "g3"],
    "half-up": ["g2", "g3"],
    "payer-raw": ["g2", "g3", "g6"],
    "prefs-key": ["g2", "g6"],
    "eval-rate": ["g1"],
    "import-api": ["g1"],
    "mutates-prefs": ["g2"],
    "slow": ["g6"],
}

core: list[tuple[str, str, bool, str]] = []
ext: list[tuple[str, str, bool, str]] = []


def item(kind: list, key: str, what: str, ok: bool, why: str = "") -> None:
    kind.append((key, what, ok, why))
    print(f"[{'達成' if ok else '未達'}] {key:<4} {what}" + ("" if ok else f" —— {why}"), flush=True)


def read_stages(out: pathlib.Path) -> dict[str, dict]:
    p = out / "stages.tsv"
    if not p.exists():
        return {}
    with p.open() as f:
        return {r["stage"]: r for r in csv.DictReader(f, delimiter="\t")}


def gauntlet(scratch: pathlib.Path, ws: pathlib.Path, out: pathlib.Path) -> tuple[int, dict]:
    env = {**os.environ, "RUNS": str(scratch / "runs"), "FINAL_PORT_BASE": os.environ.get("FINAL_PORT_BASE", "18461")}
    r = subprocess.run(["bash", str(scratch / "gauntlet.sh"), str(ws), str(out)], env=env, capture_output=True, text=True, timeout=1200)
    (out.parent / f"{out.name}.log").write_text(r.stdout + r.stderr)
    return r.returncode, read_stages(out)


def main() -> int:
    scratch = pathlib.Path(sys.argv[1]).resolve()
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="final-check-", dir="/tmp/av-scratch" if pathlib.Path("/tmp/av-scratch").is_dir() else None))
    print(f"（候選工作區與 gauntlet 輸出在 {tmp}）")
    runs = {}
    for name in ["reference", *EXPECT]:
        ws = tmp / "ws" / name
        subprocess.run([sys.executable, str(HERE / "make_ws.py"), str(ws), "--variant", name], check=True, capture_output=True)
        runs[name] = gauntlet(scratch, ws, tmp / "out" / name)
        rc, st = runs[name]
        print(f"  gauntlet {name:<14} exit={rc}  " + " ".join(f"{s}={st[s]['verdict']}" for s in STAGES if s in st), flush=True)

    rc, st = runs["reference"]
    item(core, "K1", "stages.tsv 依序有 g1 g2 g2m g3 g4 g5 g6 g7，seconds 與 usd 是數字",
         list(st) == STAGES and all(re.fullmatch(r"[0-9.]+", st[s]["seconds"]) and re.fullmatch(r"[0-9.]+", st[s]["usd"]) for s in st),
         f"實際：{list(st)}")
    bad = [s for s in BLOCKING if st.get(s, {}).get("verdict") != "PASS"]
    item(core, "K2", "參考實作：g1 g2 g3 g6 g7 全部 PASS，gauntlet 結束碼 0", rc == 0 and not bad,
         f"exit={rc}；沒 PASS 的：{bad}")
    for i, (name, gates) in enumerate(EXPECT.items(), start=3):
        rc, st = runs[name]
        failed = [s for s in STAGES if st.get(s, {}).get("verdict") == "FAIL"]
        ok = rc == 1 and any(g in failed for g in gates)
        item(core, f"K{i}", f"{name}：被擋下，且在 {'/'.join(gates)} 至少一關 FAIL", ok, f"exit={rc}；FAIL 的關：{failed}")

    proto = (scratch / "gates/g5/protocol.txt").read_text() if (scratch / "gates/g5/protocol.txt").exists() else "TODO"
    fields = ["模型:", "n:", "候選 PR:", "成功:"]
    item(core, "K12", "gates/g5/protocol.txt 寫好了（沒有 TODO；有模型、n、候選 PR、成功的定義）",
         "TODO" not in proto and all(f in proto for f in fields), "還有 TODO 或缺欄位")
    rep = (scratch / "report.md").read_text() if (scratch / "report.md").exists() else "TODO"
    item(core, "K13", "report.md 填完（沒有 TODO；七關每一關都有一列）",
         "TODO" not in rep and all(re.search(rf"^\|\s*{g}\b", rep, re.M) for g in ["g1", "g2", "g3", "g4", "g5", "g6", "g7"]),
         "還有 TODO 或缺列")

    trials = sorted(p for p in (scratch / "runs").glob("t[0-9][0-9]") if (p / "grade.json").exists())
    item(ext, "X1", "runs/ 裡至少 3 次照協定跑的 trial（有 grade.json）", len(trials) >= 3, f"只有 {len(trials)} 次")
    triage = list((scratch / "runs").glob("**/triage.tsv"))
    filled = False
    for t in triage:
        rows = [r.split("\t") for r in t.read_text().splitlines()[1:] if r.strip()]
        filled = filled or (bool(rows) and all(len(r) >= 7 and r[6].strip() for r in rows))
    item(ext, "X2", "runs/ 裡有第 4 關的凍結輸出，triage.tsv 的「真假」欄每列都填了", filled, f"找到 {len(triage)} 份 triage.tsv")
    st = runs["reference"][1]
    item(ext, "X3", "參考實作的 mutation（g2m）PASS", st.get("g2m", {}).get("verdict") == "PASS", f"{st.get('g2m', {}).get('note', '')}")
    log = (tmp / "out/reference/g6.txt")
    item(ext, "X4", "第 6 關在 shadow 放行之後有跑 canary 階段", log.exists() and "[canary]" in log.read_text(), "g6.txt 裡沒有 [canary]")
    print()
    print(f"核心 {sum(c[2] for c in core)}/{len(core)}，延伸 {sum(c[2] for c in ext)}/{len(ext)}")
    print(json.dumps({"core_ok": all(c[2] for c in core)}, ensure_ascii=False))
    return 0 if all(c[2] for c in core) else 1


if __name__ == "__main__":
    sys.exit(main())
