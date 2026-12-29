"""數字的唯一來源。印出可以直接貼進一頁的標籤，例如 [診所.現有家數 86]；check.py 用同一份重算。
用法：python practice-a/facts.py [關鍵字]"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07")]
import pandas as pd
from pslib import cohorts, data, unit
from stores import live


def facts():
    c, now, f = data.customers(), live(), {}
    snap, cac = unit.snapshot(), unit.allocate_cac("2026-01", "2026-12"); new = c[c.start_month >= "2026-01"]
    pay = {s: cac[s] * (new.segment == s).sum() for s in data.SEGMENTS}; total = sum(v["mrr"] for v in snap.values())
    for s in data.SEGMENTS:
        g = c[c.segment == s]; k = cohorts.survival(g, 24)
        f |= {f"{s}.現有家數": f"{snap[s]['n']}", f"{s}.月費合計": f"{snap[s]['mrr'] / 1e4:.1f}萬", f"{s}.占收入": f"{snap[s]['mrr'] / total:.0%}",
              f"{s}.滿12月還在": f"{k[12]:.0%}", f"{s}.滿24月還在": f"{k[24]:.0%}", f"{s}.2026新客": f"{(new.segment == s).sum()}",
              f"{s}.獲客成本": f"{cac[s]:.0f}元", f"{s}.占獲客支出": f"{pay[s] / sum(pay.values()):.0%}", f"{s}.買出勤": f"{now[now.segment == s].att.sum()}"}
    d = data.load("deals"); z = d[d.result != "進行中"]; t = d[d.interviewed == 1].reason_by_customer
    f |= {"商機.結案": f"{len(z)}", **{f"商機.{r}": f"{(z.result == r).sum()}" for r in ("贏", "沒有決定", "輸給競品")}, "電訪.通數": f"{len(t)}",
          "電訪.沒人負責": f"{(t == '沒有人負責導入').sum()}", "電訪.怕店長不用": f"{(t == '擔心店長不用').sum()}", "電訪.價格": f"{(t == '價格').sum()}"}
    k = pd.read_csv(Path(__file__).parent / "clinics_20.csv"); n = k[k.already_customer == 0]; a, b = n[n.source == "護理長介紹"], n[n.source == "公開名冊"]
    if k.empty or n.empty: sys.exit("診所名單是空的")
    m = data.load("finance_monthly").iloc[-1]; short = m[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].sum() - m.mrr - m.jobs_revenue
    f |= {"公司.每月短少": f"{short / 1e4:.0f}萬", "公司.跑道": f"{m.cash_end / short:.0f}個月"}
    f |= {"名單.總數": f"{len(k)}", "名單.已是客戶": f"{k.already_customer.sum()}", "名單.新診所": f"{len(n)}", "名單.願意談": f"{n.willing_to_talk.sum()}/{len(n)}",
          "名單.介紹來願意談": f"{a.willing_to_talk.sum()}/{len(a)}", "名單.名冊來願意談": f"{b.willing_to_talk.sum()}/{len(b)}",
          **{f"名單.要{w}": f"{(n.main_need == v).sum()}/{len(n)}" for w, v in (("跟診配對", "跟診配對"), ("交接", "換人交接"))}}
    return f


if __name__ == "__main__":
    got = {k: v for k, v in facts().items() if not sys.argv[1:] or sys.argv[1] in k}
    if not got: sys.exit(f"沒有「{sys.argv[1]}」這個數字；不加關鍵字可以看全部")
    group = {}
    for k, v in got.items(): group.setdefault(k.split(".")[0], []).append(f"[{k} {v}]")
    for g in group.values(): print("  " + " ".join(g))
