"""問卷、取捨題、報價紀錄、帳單四種證據的數字，印成可以直接貼進提案的標籤；check.py 用同一份重算。
用法：python practice-b/facts.py [關鍵字]"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07"), str(LAB / "ch10")]
from pslib import data, pricing
from psm import ranges
from stores import LIST, live


def facts():
    f, L = {}, live(); d, _ = pricing.psm_clean(pricing.survey()); C = pricing.conjoint()
    for s in ("合在一起", *data.SEGMENTS):
        g = d if s == "合在一起" else d[d.segment == s]; r = ranges(g); w = pricing.wtp(pricing.mnl_fit(C if s == "合在一起" else C[C.segment == s])[0])
        f |= {f"四問.{s}份數": f"{len(g)}", f"四問.{s}最佳價": f"{r['opp']:.0f}", f"四問.{s}無差異價": f"{r['ipp']:.0f}", f"四問.{s}窄範圍": "–".join(f"{x:.0f}" for x in r["narrow"]), f"四問.{s}原始範圍": "–".join(f"{x:.0f}" for x in r["wide"]),
              f"取捨.{s}範本": f"{w['範本']:.0f}", f"取捨.{s}出勤": f"{w['含出勤']:.0f}", f"取捨.{s}專人導入": f"{w['專人導入']:.0f}"}
    c = data.customers(); b = c[c.channel == "業務"]; q = b.start_month.str[5:].isin(["03", "06", "09", "12"]); y = b[b.start_month >= "2026-01"]
    f |= {"報價.談成": f"{len(b)}", "報價.照牌價": f"{(b.discount == 0).sum()}/{len(b)}", "報價.季末月平均": f"{b[q].discount.mean():.1%}", "報價.其他月平均": f"{b[~q].discount.mean():.1%}", "報價.2026超過一成": f"{(y.discount > .101).sum()}/{len(y)}",
          "報價.都停在九折每年多留": f"{(y.plan.map(LIST) * y.stores * (y.discount - .1).clip(lower=0)).sum() * 12 * (1 - data.PAY_RATE) / 1e4:.0f}萬", "報價.每月讓掉": f"{(L.plan.map(LIST) * L.discount * L.now)[L.channel == '業務'].sum() / 1e4:.1f}萬"}
    z = data.load("deals"); t = z[(z.interviewed == 1) & (z.result != "贏")]
    f |= {"商機.沒有決定": f"{(z.result == '沒有決定').sum()}/{(z.result != '進行中').sum()}", "商機.業務說價格": f"{(t.reason_by_sales == '價格太高').sum()}/{len(t)}", "商機.客戶說價格": f"{(t.reason_by_customer == '價格').sum()}/{len(t)}"}
    for s in data.SEGMENTS:
        g = L[L.segment == s]; f |= {f"帳單.{s}家數": f"{len(g)}", f"帳單.{s}占收入": f"{g.mrr.sum() / L.mrr.sum():.0%}", f"帳單.{s}每店中位數": f"{(g.mrr / g.now).median():.0f}", f"帳單.{s}年約": f"{(g.billing == '年繳').mean():.0%}"}
    return f


if __name__ == "__main__":
    got = {k: v for k, v in facts().items() if not sys.argv[1:] or sys.argv[1] in k}
    if not got: sys.exit(f"沒有「{sys.argv[1]}」這個數字；不加關鍵字可以看全部")
    group = {}
    for k, v in got.items(): group.setdefault(k.split(".")[0] + ("・合在一起" if "合在一起" in k else next((s for s in data.SEGMENTS if s in k), "")), []).append(f"[{k} {v}]")
    for g in group.values(): print("  " + " ".join(g))
