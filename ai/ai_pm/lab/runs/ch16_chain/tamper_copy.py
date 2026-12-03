#!/usr/bin/env python3
"""故意改錯的對照組：把 artifacts/ 複製到指定目錄，改五處，讓 trace.py chain 應該抓到五個 FAIL。

  uv run python runs/ch16_chain/tamper_copy.py /tmp/chain_tamper
  uv run python scripts/trace.py chain --artifacts /tmp/chain_tamper/artifacts
"""
import pathlib
import shutil
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent.parent
dst = pathlib.Path(sys.argv[1]) / "artifacts"
if dst.exists():
    shutil.rmtree(dst)
shutil.copytree(LAB / "artifacts", dst)
EDITS = {
    "prd.md": [
        # (a) REQ-04 對到不存在的 PRB 與 INS
        ("| REQ-04 | 用對方時區講的時間照對方時區解讀、換算成台北時間，回覆寫出換算 | PRB-01 | INS-03 |",
         "| REQ-04 | 用對方時區講的時間照對方時區解讀、換算成台北時間，回覆寫出換算 | PRB-03 | INS-09 |"),
        # (d) 引用不存在的指標
        ("MET-11 基準", "MET-17 基準"),
        # (e) 對應表的引用不是逐字
        ("`分不清就用 clarify 問。`", "`分不清就問。`"),
    ],
    "acceptance.md": [
        # (c) AC 對到不在 PRD 需求表的 REQ（REQ-05 是 Could）
        ("| AC-23 | 確認時寫入失敗（時段剛被訂走） | REQ-02 |", "| AC-23 | 確認時寫入失敗（時段剛被訂走） | REQ-05 |"),
        # (c) AC 沒有對到任何 REQ
        ("| AC-09 | 分清房名與城市，分不清就追問 | REQ-06 |", "| AC-09 | 分清房名與城市，分不清就追問 | — |"),
    ],
}
for name, reps in EDITS.items():
    p = dst / name
    s = p.read_text(encoding="utf-8")
    for a, b in reps:
        if a not in s:
            sys.exit(f"{name}: 找不到要改的文字：{a[:30]}")
        s = s.replace(a, b, 1)
    p.write_text(s, encoding="utf-8")
print(f"wrote {dst}（prd.md 改 3 處、acceptance.md 改 2 處）")
