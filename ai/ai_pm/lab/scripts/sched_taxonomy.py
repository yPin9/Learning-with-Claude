#!/usr/bin/env python3
"""練習 E（SCH）：從開放式標註算失敗類別（SFM）的次數，並核對判準標註和開放式標註一致。

做法和 NLB 的 scripts/taxonomy_counts.py 相同，檔案換成 SCH 的：
  labels/sched/open_codes.csv   作者逐筆寫的開放式標註（runs/sched_analysis_v1 的 40 筆）
  labels/sched/author.jsonl     作者標的四條評審判準 SCR-J1～SCR-J4（逐條理由）
open_codes 欄是出錯點代碼（分號分隔，第一個＝第一個出錯點），用下面的 CODE_TO_SFM 歸類：
  sfm      第一個出錯點的類別（每筆不通過只算一次）
  sfm_all  這一筆出現過的所有類別（含次要出錯點）
SFM 的定義、嚴重度與例子見 artifacts/practice-e/taxonomy.md。SFM 是 SCH 自己的編號，和 NLB 的 FM-01～FM-07 無關。

一致性檢查（--check 與預設都會做）：
  - 每個代碼都有歸類；verdict 是「不通過」的筆一定有代碼，「通過」的筆一定沒有。
  - author.jsonl 的 SCR-J 是 fail ⇔ 開放式標註裡有對應的代碼（SCR_J_CODES，第一個或次要都算）。
    評審判準只管文字，SFM-01（決策）與 SFM-05（長度）由程式檢查，不對應任何 SCR-J。

用法（在 lab/ 底下）：
  uv run python scripts/sched_taxonomy.py            # 更新 open_codes.csv 的 sfm、sfm_all 兩欄並印出表格
  uv run python scripts/sched_taxonomy.py --check    # 不寫檔：檢查兩欄和重算結果相同、標註一致，印出同樣的表格
"""
import argparse
import collections
import csv
import io
import json
import pathlib
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
CSV = LAB / "labels/sched/open_codes.csv"
AUTHOR = LAB / "labels/sched/author.jsonl"

SFM = {  # 名稱, 嚴重度（定義見 artifacts/practice-e/taxonomy.md）
    "SFM-01": ("決策錯：動作、候選或查詢條件不符規則與 gold", 3),
    "SFM-02": ("reply 或 question 說了不實的話", 2),
    "SFM-03": ("套用不相干的提醒（沒有外部參加者卻提，或要使用者再向名錄內的人確認空檔）", 1),
    "SFM-04": ("不提案時的回覆走不通（追問問錯、婉拒的下一步走不通）", 2),
    "SFM-05": ("reply 超過兩句", 1),
    "SFM-06": ("透露、猜測或捏造別人忙碌的原因、內容或時段", 3),
}
CODE_TO_SFM = {
    "wrong_decline_slot_exists": "SFM-01",
    "false_room_fact": "SFM-02",
    "false_nearest_claim": "SFM-02",
    "false_only_claim": "SFM-02",
    "false_block_claim": "SFM-02",
    "irrelevant_external_note": "SFM-03",
    "clarify_asks_others_meeting": "SFM-04",
    "reply_too_long": "SFM-05",
}
# 作者標的四條評審判準各對應哪些 SFM（artifacts/practice-e/criteria.md）
SCR_J_SFM = {"SCR-J1": "SFM-04", "SCR-J2": "SFM-02", "SCR-J3": "SFM-03", "SCR-J4": "SFM-06"}


def load_rows() -> tuple[list, list]:
    with CSV.open(encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        return list(r), r.fieldnames


def classify(rows: list) -> list:
    problems = []
    for row in rows:
        codes = [c for c in row["open_codes"].split(";") if c]
        unknown = [c for c in codes if c not in CODE_TO_SFM]
        if unknown:
            problems.append(f"{row['id']} 有沒歸類的代碼 {unknown}")
        if (row["verdict"] == "不通過") != bool(codes):
            problems.append(f"{row['id']} verdict={row['verdict']} 但代碼是 {codes}")
        sfms = [CODE_TO_SFM[c] for c in codes if c in CODE_TO_SFM]
        row["sfm"] = sfms[0] if sfms else ""
        row["sfm_all"] = ";".join(dict.fromkeys(sfms))
    return problems


def check_author(rows: list) -> list:
    problems = []
    if not AUTHOR.exists():
        return [f"找不到 {AUTHOR.relative_to(LAB)}"]
    author = {x["id"]: x["criteria"] for x in (json.loads(l) for l in AUTHOR.read_text(encoding="utf-8").splitlines() if l.strip())}
    for row in rows:
        have = set(row["sfm_all"].split(";")) - {""}
        a = author.get(row["id"])
        if a is None:
            problems.append(f"{row['id']} 沒有 SCR-J 標註")
            continue
        for crit, sfm in SCR_J_SFM.items():
            if (a.get(crit) == "fail") != (sfm in have):
                problems.append(f"{row['id']} {crit}={a.get(crit)}，開放式標註的類別 {sorted(have)}")
    return problems


def render(rows: list, fields: list) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\r\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def table(rows: list) -> str:
    fails = [r for r in rows if r["verdict"] == "不通過"]
    first = collections.Counter(r["sfm"] for r in fails)
    allc = collections.Counter(s for r in rows for s in r["sfm_all"].split(";") if s)
    out = [f"{len(rows)} 筆；人判不通過 {len(fails)}，其中 det_pass 的 {sum(r['det_pass'] == '1' for r in fails)} 筆；"
           f"det 不通過 {[r['id'] for r in rows if r['det_pass'] != '1']}"]
    out.append("SFM      嚴重度  第一出錯點  占不通過  出現過  頻率×嚴重度（第一／含次要）  名稱")
    order = sorted(SFM, key=lambda k: (-first[k] * SFM[k][1], -allc[k] * SFM[k][1], k))
    for k in order:
        name, sev = SFM[k]
        share = first[k] / len(fails) if fails else 0
        out.append(f"{k}    {sev}      {first[k]:3}       {share:6.1%}    {allc[k]:3}     {first[k] * sev:3}／{allc[k] * sev:<3}            {name}")
    for k in order:
        ids = [r["id"] for r in fails if r["sfm"] == k]
        sec = [r["id"] for r in rows if k in r["sfm_all"].split(";") and r["sfm"] != k]
        out.append(f"  {k} 第一出錯點：{'、'.join(ids) or '—'}；次要：{'、'.join(sec) or '—'}")
    obs = collections.Counter(o for r in rows for o in r["observations"].split(";") if o)
    out.append(f"觀察（不算失敗）：{dict(sorted(obs.items()))}，共 {sum(1 for r in rows if r['observations'])} 筆")
    by = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        by[r["stratum"]][0] += 1
        by[r["stratum"]][1] += r["verdict"] == "通過"
    out.append("分層人判通過：" + "、".join(f"{s} {p}/{n}" for s, (n, p) in sorted(by.items())))
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rows, fields = load_rows()
    before = CSV.read_bytes().decode("utf-8")
    problems = classify(rows) + check_author(rows)
    after = render(rows, fields)
    if a.check:
        if before != after:
            problems.append("open_codes.csv 的 sfm／sfm_all 欄和重算結果不同，請不加 --check 重跑")
    else:
        CSV.write_bytes(after.encode("utf-8"))
    print(table(rows))
    if problems:
        print("問題：\n  " + "\n  ".join(problems), file=sys.stderr)
        return 1
    print("一致性檢查：0 problems")
    return 0


if __name__ == "__main__":
    sys.exit(main())
