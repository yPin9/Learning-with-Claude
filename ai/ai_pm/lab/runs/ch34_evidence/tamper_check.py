#!/usr/bin/env python3
"""對照組：把 artifacts/case-study.md、evidence-index.md 複製到 /tmp/aipm_ch34_tamper/<種類>/，各故意改錯一處，
確認 `trace.py evidence` 每一種都 exit 1。在 lab/ 底下執行：uv run python runs/ch34_evidence/tamper_check.py
全部都被擋下時 exit 0（freeze_sql.py 需要 exit 0），任何一種沒被擋下 exit 1。"""
import pathlib
import shutil
import subprocess
import sys

LAB = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path("/tmp/aipm_ch34_tamper")
CASES = [  # (名稱, 檔案, 原文, 改成)
    ("path", "evidence-index.md", "`runs/ch32_compare/g02_name_leak_v1.txt`", "`runs/ch32_compare/g02_name_leak_v9.txt`"),
    ("heading", "evidence-index.md", "《8. 已知的限制》", "《8. 已知限制》"),
    ("no_evidence", "evidence-index.md", "| EV-37 | C25 |", "| EV-37 | C26 |"),  # C25 的兩條證據都改走
    ("no_evidence", "evidence-index.md", "| EV-38 | C25 |", "| EV-38 | C26 |"),
    ("wrong_section", "evidence-index.md", "《10. 限制》 `沒有第二位標註者`", "《8. 成本與延遲》 `沒有第二位標註者`"),
    ("duplicate_claim", "case-study.md", "〔C3〕", "〔C2〕"),
    ("verbatim", "evidence-index.md", "`代理指標：150 筆，fail 41`", "`代理指標：150 筆，fail 14`"),
]


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    bad = 0
    names = list(dict.fromkeys(c[0] for c in CASES))
    for name in names:
        d = OUT / name
        d.mkdir(parents=True)
        for f in ("case-study.md", "evidence-index.md"):
            shutil.copy(LAB / "artifacts" / f, d / f)
        edits = [(f, o, n) for k, f, o, n in CASES if k == name]
        broken = False
        for fname, old, new in edits:
            p = d / fname
            s = p.read_text(encoding="utf-8")
            if s.count(old) != 1:
                print(f"{name}: 找不到要改的那一處（{old}），對照組沒建成")
                broken = True
                continue
            p.write_text(s.replace(old, new), encoding="utf-8")
        if broken:
            bad += 1
            continue
        fname = "、".join(dict.fromkeys(f for f, _, _ in edits))
        old = "；".join(o for _, o, _ in edits)
        new = "；".join(n for _, _, n in edits)
        r = subprocess.run([sys.executable, str(LAB / "scripts" / "trace.py"), "evidence",
                            "--case", str(d / "case-study.md"), "--index", str(d / "evidence-index.md")],
                           capture_output=True, text=True, cwd=LAB)
        probs = [ln.strip() for ln in r.stdout.splitlines()
                 if ln.strip().startswith("- (") or ln.strip().startswith("[FAIL] (")]
        total = [ln for ln in r.stdout.splitlines() if ln.startswith("總計")]
        ok = r.returncode == 1
        bad += not ok
        print(f"{name:16} 改 {fname}：{old} → {new}")
        print(f"{'':16} exit={r.returncode}（{'擋下' if ok else '沒擋下'}）；{total[0] if total else ''}")
        for x in probs[:3]:
            print(f"{'':16} {x.replace(str(OUT.resolve()), str(OUT))}")
    print(f"對照組 {len(names)} 種，擋下 {len(names) - bad} 種")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
