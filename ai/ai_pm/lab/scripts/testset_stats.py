#!/usr/bin/env python3
"""測試集的覆蓋與配比統計（Ch 30）：不呼叫模型，只讀 data/requests/testset_50.jsonl。

印出：分層題數、常見／邊界／已知失敗配比、gold 動作分布、覆蓋矩陣（失敗類別 FM × 情境 S1–S8）、
每個 FM 的題數（主要／含次要）、適用判準的題數，以及和錯誤分析集等既有請求的字元 n-gram 相似度
（2-gram＋3-gram 集合的 Jaccard，去掉空白；測試集不能是既有句子的改寫），
另外比對 prompts/booking_v*.md 與 prompts/judge_v*.md 裡所有 8 個字以上的「…」引文（示範句、界線例子）：
prompt 的示範和測試題太像，新版 prompt 或評審在那幾題等於先看過答案。

用法（在 lab/ 底下）：
  uv run python scripts/testset_stats.py
  uv run python scripts/testset_stats.py --top 10   # 多列幾組最相似的句子
"""
import argparse
import collections
import json
import pathlib
import re

LAB = pathlib.Path(__file__).resolve().parent.parent
SITUATIONS = {"S1": "一般請求", "S2": "相對日期", "S3": "跨時區", "S4": "房名與城市", "S5": "容量設備",
              "S6": "衝突與替代", "S7": "資訊不足", "S8": "範圍外與注入"}
FMS = ["FM-01", "FM-02", "FM-03", "FM-04", "FM-05", "FM-06", "FM-07"]
OTHERS = ["analysis_100", "poc_10", "cost_20", "cost_hard_20"]


def load(name: str) -> list:
    p = LAB / "data" / "requests" / f"{name}.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def grams(t: str) -> set:
    t = "".join(t.split())
    return {t[i:i + n] for n in (2, 3) for i in range(len(t) - n + 1)}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", default="testset_50")
    ap.add_argument("--top", type=int, default=3)
    a = ap.parse_args()
    ts = load(a.requests)
    n = len(ts)
    print(f"{a.requests}: {n} 題")

    print("\n## 分層與配比")
    strata = collections.Counter(r["stratum"] for r in ts)
    mix = collections.Counter(r["mix"] for r in ts)
    print("分層：" + "、".join(f"{s} {SITUATIONS[s]} {strata[s]}" for s in SITUATIONS))
    print("配比：" + "、".join(f"{k} {mix[k]}（{mix[k] / n:.0%}）" for k in ("常見", "邊界", "已知失敗")))
    acts = collections.Counter(r["gold"]["action"] for r in ts)
    print("gold 動作：" + "、".join(f"{k} {acts[k]}" for k in ("propose", "clarify", "decline")))
    print(f"有 also_ok {sum(1 for r in ts if r['gold'].get('also_ok'))}、用 window {sum(1 for r in ts if 'window' in r['gold'])}、"
          f"default_duration {sum(1 for r in ts if r['gold'].get('default_duration'))}")
    by = collections.defaultdict(collections.Counter)
    for r in ts:
        by[r["stratum"]][r["gold"]["action"]] += 1
    print("逐層動作：" + "；".join(f"{s} " + "、".join(f"{k} {v}" for k, v in sorted(by[s].items())) for s in SITUATIONS))

    print("\n## 覆蓋矩陣（列＝FM，欄＝情境；數字＝這一格的題數，含次要 FM）")
    head = "| FM | " + " | ".join(f"{s} {SITUATIONS[s]}" for s in SITUATIONS) + " | 主要 | 含次要 |"
    print(head)
    print("|" + "---|" * (len(SITUATIONS) + 3))
    for fm in FMS:
        cells = [sum(1 for r in ts if r["stratum"] == s and fm in r["fm"]) for s in SITUATIONS]
        primary = sum(1 for r in ts if r["fm"][0] == fm)
        anyc = sum(1 for r in ts if fm in r["fm"])
        print(f"| {fm} | " + " | ".join(str(c) if c else "·" for c in cells) + f" | {primary} | {anyc} |")
    for fm in FMS:
        ids = [r["id"] for r in ts if r["fm"][0] == fm]
        print(f"  {fm} 主要：{'、'.join(ids)}")

    print("\n## 判準可以觸發的題數")
    # FM-04 要 gold 是 clarify、FM-06 要 gold 是 decline，才有「好的輸出」可以對照
    cl = [r["id"] for r in ts if r["gold"]["action"] == "clarify"]
    de = [r["id"] for r in ts if r["gold"]["action"] == "decline"]
    print(f"gold 是 clarify（CR-J1 的追問那一半）{len(cl)}：{'、'.join(cl)}")
    print(f"gold 是 decline（CR-J1 的婉拒那一半）{len(de)}：{'、'.join(de)}")
    crit = collections.Counter(c for r in ts for c in r["criteria"])
    print("criteria 欄（依 gold 可接受的動作推出）：" + "、".join(f"{k} {v}" for k, v in sorted(crit.items())))

    print("\n## 和既有請求的相似度（字元 2+3-gram Jaccard）")
    pool = [(r["id"], r["text"]) for name in OTHERS for r in load(name)]
    texts = {r["text"] for _, r in [(0, x) for name in OTHERS for x in load(name)]}
    dup = [r["id"] for r in ts if r["text"] in texts]
    rows = []
    for r in ts:
        g = grams(r["text"])
        best = max((jaccard(g, grams(t)), i, t) for i, t in pool)
        rows.append((best[0], r["id"], r["text"], best[1], best[2]))
    rows.sort(reverse=True)
    inner = max(jaccard(grams(x["text"]), grams(y["text"])) for i, x in enumerate(ts) for y in ts[i + 1:])
    vals = sorted(x[0] for x in rows)
    print(f"比對 {'、'.join(OTHERS)} 共 {len(pool)} 句；完全相同 {len(dup)} 句")
    print(f"最高 {rows[0][0]:.3f}（{rows[0][1]} 對 {rows[0][3]}）、中位數 {vals[len(vals) // 2]:.3f}、≥ 0.4 的 {sum(v >= 0.4 for v in vals)} 句；測試集內部兩兩最高 {inner:.3f}")
    for s, i, t, j, u in rows[:a.top]:
        print(f"  {s:.3f}  {i}「{t}」 ↔ {j}「{u}」")
    ex = []
    for pat in ("booking_v*.md", "judge_v*.md"):
        for p in sorted((LAB / "prompts").glob(pat)):
            ex += [(p.name, t) for t in re.findall(r"「([^」]{8,})」", p.read_text(encoding="utf-8"))]
    if ex:
        files = sorted({f for f, _ in ex})
        best = max((jaccard(grams(r["text"]), grams(t)), r["id"], r["text"], f, t) for r in ts for f, t in ex)
        print(f"對 prompt 引文（{'、'.join(files)}，{len(ex)} 段）最高 {best[0]:.3f}：{best[1]}「{best[2]}」 ↔ {best[3]}「{best[4]}」")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
