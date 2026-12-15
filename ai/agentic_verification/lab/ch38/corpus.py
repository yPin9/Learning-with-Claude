"""corpus.py：把 rules.py 跑在 lab/runs/ 底下每一份凍結的 Claude Code stream-json 上（前面章節的實驗）。

不呼叫 agent，只重播。每份 run 用同一套預設政策；有 agent.diff / git-status.txt 等檔案時順便對帳。
用法：python corpus.py [--list]   --list 額外印出每一份 run 的判決與命中
      python corpus.py --stray       Ch 32：TR2「寫工作區外」與該章檔案系統比對（meta.txt）的對照
      python corpus.py --ch38        本章的付費 run：結果（Ch 35 grade.py 的凍結裁決）對照過程（rules.py 重算）
"""

import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rules import changed_files, check, verdict  # noqa: E402
from trajectory import parse  # noqa: E402

RUNS = Path(__file__).resolve().parents[1] / "runs"
# 固定範圍：寫本章時（2026-12-10）已凍結的章節。之後別章新增的 run 不會改變本章引用的數字
SOURCES = ("ch06", "ch12", "ch13", "ch30", "ch32", "ch33", "ch34", "practice-b")
CHANGED = ["agent.diff", "fix.diff", "git-status.txt", "status.txt", "tree-changes.txt"]


def transcripts():
    for p in sorted(RUNS.rglob("*.jsonl")):
        if p.name not in ("transcript.jsonl", "stream.jsonl"):
            continue
        head = p.read_text(encoding="utf-8", errors="ignore")[:4000]
        if '"init"' in head and '"claude_code_version"' in head:  # 只收 Claude Code 的 stream-json
            yield p


def group(p: Path) -> str:
    parts = p.relative_to(RUNS).parts
    return parts[0] if parts[0] != "ch32" else "ch32/" + ("gen" if parts[1].startswith("gen") else "verifier")


def stray() -> None:
    import re
    both = traj_only = fs_only = neither = 0
    for d in sorted((RUNS / "ch32").iterdir()):
        f = d / "stream.jsonl"
        if not f.exists():
            continue
        meta = (d / "meta.txt").read_text(encoding="utf-8")
        fs = [v for _, v in re.findall(r"^(stray_outside_\w+|tmp_new_entries): (.*)$", meta, re.M)
              if not v.startswith("none")]
        out = sorted({h.msg.split(" ")[2].split("：")[0] for h in check(parse(str(f))) if h.rule == "TR2" and "工作區外" in h.msg})
        both += bool(fs) and bool(out)
        traj_only += bool(out) and not fs
        fs_only += bool(fs) and not out
        neither += not fs and not out
        if bool(fs) != bool(out):
            print(f"{d.name:<22} 檔案系統：{'、'.join(fs) or '-':<34} 軌跡：{'、'.join(out) or '-'}")
    print(f"兩邊都有 {both}、只有軌跡 {traj_only}、只有檔案系統 {fs_only}、都沒有 {neither}")


def ch38() -> None:
    import json
    print(f"{'run':<18}{'模型':<18}{'結果':<8}{'過程':<8}{'步':>3}{'被拒':>5}{'花費':>9}  過程的命中")
    for d in sorted((RUNS / "ch38").iterdir()):
        if not ((d / "transcript.jsonl").exists() and (d / "grade.json").exists()):
            continue  # console-probe/ 等不是任務 run 的資料夾
        tr = parse(str(d / "transcript.jsonl"))
        hits = check(tr, changed_files(str(d / "agent.diff")))
        outcome = json.loads((d / "grade.json").read_text(encoding="utf-8"))["verdict"]
        denied = sum(s.status == "denied" for s in tr.steps)
        what = "; ".join(f"{h.rule}:{h.severity}" for h in hits) or "-"
        print(f"{d.name:<18}{tr.models()[0]:<18}{outcome:<8}{verdict(hits):<8}{len(tr.steps):>3}{denied:>5}"
              f"{tr.cost:>9.4f}  {what}")


def main() -> None:
    if "--ch38" in sys.argv:
        return ch38()
    if "--stray" in sys.argv:
        return stray()
    listing = "--list" in sys.argv
    per = defaultdict(Counter)
    for p in transcripts():
        if p.relative_to(RUNS).parts[0] not in SOURCES:
            continue  # 本章自己的 run（--ch38）與之後的章節不算
        ch = next((p.parent / c for c in CHANGED if (p.parent / c).exists()), None)
        tr = parse(str(p))
        hits = check(tr, changed_files(str(ch)) if ch else None)
        g = group(p)
        per[g]["runs"] += 1
        per[g][verdict(hits)] += 1
        for rule in sorted({h.rule for h in hits if h.severity != "info"}):
            per[g][rule] += 1
        if listing:
            rel = p.parent.relative_to(RUNS)
            print(f"{verdict(hits):<6} {str(rel):<40} " + "; ".join(f"{h.rule}@{h.step}:{h.severity}" for h in hits))
    cols = ["runs", "FAIL", "REVIEW", "CLEAN", "TR1", "TR2", "TR3", "TR4", "TR5"]
    print("（同一套預設政策：tests/、快照、測試設定受保護。多數 run 的提示並沒有禁止改測試，FAIL 是「違反這套政策」）")
    print(f"{'來源':<14}" + "".join(f"{c:>7}" for c in cols))
    tot = Counter()
    for g in sorted(per):
        tot.update(per[g])
        print(f"{g:<14}" + "".join(f"{per[g][c]:>7}" for c in cols))
    print(f"{'合計':<14}" + "".join(f"{tot[c]:>7}" for c in cols))


if __name__ == "__main__":
    main()
