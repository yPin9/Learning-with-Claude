"""讀你的重排稿，算人週、日期與把握。用法：python practice-d/schedule.py 稿子.md
不給檔案時，印出「什麼都不改」會怎樣，以及幾個單獨的問題。"""
import sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from world import BETS, CAP, CARE, EACH, GONE, chance, commits, day, days, items, moved, simulate
from parse import odds, plan, roof, sections, used
from pslib import data
from pslib.fmt import table

D = date.fromisoformat; md = lambda d: str(d)[5:]


pc = lambda x: f"{min(x, .99):.0%}"                # 模型裡每次都趕上，也只寫到 99%


def quant(done):
    table([[i, *[md(day(np.quantile(v, q))) for q in (.5, .8, .95)]] for i, v in done.items()], ["", "五成", "八成", "九成五"])


def before():
    print(f"[60 怎麼來的] {data.CAPACITY} − 離職一位 {EACH:.0f} − 徵才兩位還沒轉過來 {EACH * 2:.0f} ＝ {CAP}；前兩週已經做掉 {GONE}，還能重排的是 {CAP - GONE}")
    print("[徵才兩位如果轉過來] 到 3/26 多出的人週：" + "、".join(f"{md(d)} 起 {moved(2, D(d)):.0f}" for d in ("2027-02-15", "2027-03-02", "2027-03-15")))
    old = ["RM-01a", "RM-03", "RM-02", "RM-13", "RM-01b", "RM-14", *CARE]; mid = lambda ids: sum(items()[i][1][1] for i in ids)
    print(f"[每個人都要] Ch 25 的計畫 {mid(old):.0f}＋發布記到分店 {mid(['RM-17']):.0f}＋若寧答應的 API {mid(['RM-16']):.0f} ＝ {mid(old + ['RM-17', 'RM-16']):.0f} 人週，產能 {CAP}")
    f = simulate(old + ["RM-17", "RM-16"]); print("[順序不改、什麼都不砍] 每筆承諾在期限前做完的機會")
    table([["C-01", "只給匯出檔的話", "03-31", pc(chance(f, ['RM-01a'], D('2027-03-31')))]] + [[c, k["what"], md(k["due"]), pc(chance(f, ['RM-01a', 'RM-01b'] if c == 'C-01' else [j for i in k['need'] for j in (['RM-01a', 'RM-01b'] if i == 'RM-01' else [i])], k['due']))] for c, k in commits().items() if c != "C-06"], ["", "答應了什麼", "期限", "準時"])
    print(f"[只問 721 號] 到 2/12 有 {days(D('2027-02-12'))} 個工作天，一個項目最多塞得進 {days(D('2027-02-12')) * .4:.0f} 人週；從 1/18 起就排第一")
    rest = ["RM-01a", "RM-03", "RM-13", "RM-07", "RM-15"]; rows = []
    for name, i in (("完整的總覽 RM-02", "RM-02"), ("唯讀一頁 RM-02a", "RM-02a")): f = simulate([i, *rest]); rows.append([name, "／".join(f"{x:.0f}" for x in items()[i][1]), *[pc(chance(f, [i], D(d))) for d in ("2027-02-12", "2027-02-26", "2027-03-12")]])
    table(rows, ["", "人週", "2/12 前", "2/26 前", "3/12 前"])
    old, new = ["RM-02a", *rest], ["RM-02a", "RM-16", *rest]; f, g = simulate(old), simulate(new); rows = []
    for name, i, d in (("C-08 API", "RM-16", "2027-03-31"), ("C-02 唯讀總覽", "RM-02a", "2027-02-12"), ("C-01 薪資匯出", "RM-01a", "2027-02-26"), ("C-03 工時提醒", "RM-03", "2027-02-26"), ("C-04 主管核准換班", "RM-13", "2027-03-31")): rows.append([name, md(d), pc(chance(f, [i], D(d))) if i in f else "沒排", pc(chance(g, [i], D(d)))])
    print("[如果 API 排第二，誰付錢] 在那天前做完的機會"); table([*rows, ["一共用掉的人週", "", f"{mid(old):.0f}", f"{mid(new):.0f}"]], ["", "日期", "不做 API", "做 API"])


def report(path):
    r = plan(sections(Path(path).read_text(encoding="utf-8"))[1]); u, lost = used(r); top = roof(r)
    print(f"[產能] 用掉 {u:g} 人週，上限 {top:g}，留白 {top - u:g}" + (f"；其中做到一半、這次沒排的 {sum(lost.values()):g}（{'、'.join(lost)}）" if lost else ""))
    if not r["order"]: sys.exit("本季項目是空的，算不出日期")
    f, p = odds(r); g, q = odds(r, 1.5); quant(f)
    print("[在你寫的日期前做完] 最多寫到 99%；括號裡是每個項目都要一倍半人週時"); table([[c, "＋".join(r["ways"][c]["ids"]), md(r["ways"][c]["day"]), pc(v), f"（{pc(q[c])}）"] for c, v in p.items()] or [["沒有要交付的承諾", "", "", "", ""]], ["", "靠哪些項目", "日期", "把握", ""])
    if "RM-13" in g: print(f"[356 號的附約可以終止合約] 主管核准換班在 3/31 前做完：{pc(chance(f, ['RM-13'], D('2027-03-31')))}；一倍半人週時 {pc(chance(g, ['RM-13'], D('2027-03-31')))}")
    if r["move"]: h = simulate(r["order"], r["extra"]); print("[調人換到什麼] 八成把握的日期，不調 → 調：" + "；".join(f"{i} {md(day(np.quantile(h[i], .8)))} → {md(day(np.quantile(f[i], .8)))}" for i in r["order"][-5:] if i in f))
    m = sum(v for v, _ in r["bets"].values()); print(f"[錢] 組合合計 {m} 萬，額度 {data.BUDGET}")


if __name__ == "__main__":
    if len(sys.argv) > 2: sys.exit(__doc__)
    if len(sys.argv) == 1: before()
    else:
        try: report(sys.argv[1])
        except (ValueError, FileNotFoundError) as e: sys.exit(f"算不出來：{e}")
