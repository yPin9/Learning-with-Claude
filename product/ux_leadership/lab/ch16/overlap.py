"""四位評估者的發現有多少重疊、多一個人多找到多少。資料是作者設定的合成資料。"""
import csv
from itertools import combinations
from statistics import mean

WHO = "ABCD"
rows = [r for r in csv.DictReader(open("ch16/findings.csv", encoding="utf-8")) if any(r[w] for w in WHO)]
found = {w: {r["code"] for r in rows if r[w]} for w in WHO}
union = set().union(*found.values())

if __name__ == "__main__":
    print(f"[各自找到] " + "、".join(f"{w} {len(found[w])} 個" for w in WHO) + f"；合併去重後 {len(union)} 個")
    print("[兩兩重疊] 兩人都找到 ÷ 兩人合起來找到")
    pairs = []
    for a, b in combinations(WHO, 2):
        both, either = found[a] & found[b], found[a] | found[b]
        pairs.append(len(both) / len(either))
        print(f"  {a}×{b}  {len(both)}/{len(either)} = {pairs[-1]:.0%}")
    print(f"  六組平均 {mean(pairs):.0%}")
    print("[一個問題被幾個人找到]")
    hits = [sum(c in found[w] for w in WHO) for c in union]
    print("  " + "、".join(f"{k} 人：{hits.count(k)} 個" for k in (1, 2, 3, 4)))
    print("[找幾個人] 所有組合的平均，分母是四人合併後的清單")
    for k in (1, 2, 3, 4):
        got = [len(set().union(*(found[w] for w in c))) for c in combinations(WHO, k)]
        print(f"  {k} 人：平均 {mean(got):4.1f} 個（{mean(got) / len(union):.0%}），最少 {min(got)}、最多 {max(got)}")
    print(f"[還漏多少] Good–Turing 粗估：只被一人找到 {hits.count(1)} 個 ÷ 總共回報 {sum(hits)} 次 = {hits.count(1) / sum(hits):.0%}")
