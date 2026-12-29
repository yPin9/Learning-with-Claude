"""先算再寫。用法（在 lab/ 底下）：
  python final/facts.py budget            400 萬裡有多少是薪水、多少是現金；額度變小之後誰排第一
  python final/facts.py jia               甲免費：我們知道什麼、不跟和跟降各要付多少
  python final/facts.py bid               C-07 提前之後，投標擠到誰
  python final/facts.py names [關鍵字]    可以貼進文件的數字標籤
  python final/facts.py plan 資料夾       重算你那一份的現金與日期"""
import re, sys
from datetime import date
from functools import lru_cache
import numpy as np
from world import BUDGET, CAP, LOST, MOVE_FROM, SLOW, WEEK, cash, ch25, chance, chain_share, commits, items, jia, metrics, module, moved, mrr, simulate
from pslib import data, pnl, portfolio, unit
from pslib.fmt import table

UNIT = r"(個月|萬|%|家|店|元|筆|通)"
sys.path.insert(0, str(metrics.LAB / "ch09"))
from one_percent import allowed


@lru_cache
def facts():
    """{名稱: (值, 單位, 算法)}；值可以是 2027-10 或 7/17 這種字。"""
    T = {}
    def put(k, v, u, how): T[k] = (v, u, how)
    for k, s in module("practice-a/facts.py").facts().items():                       # 區隔、商機、電訪沿用練習 A 的算法；那裡的 20 家名單不屬於 Final
        if k.split(".")[0] in (*data.SEGMENTS, "商機", "電訪"): m = re.fullmatch(rf"([\d.,]+){UNIT}?", s); put(k, float(m[1].replace(",", "")), m[2] or ("通" if k[:2] == "電訪" else "筆" if k[:2] == "商機" else "家"), "練習 A 的 facts.py")
    for k, tag, how in (("月費", "月費@2026-12", "含出勤，不含徵才"), ("每月短少", "短少@2026-12", "費用－月費－徵才收入"), ("跑道", "跑道@2026-12", "現金÷每月短少，看生意"), ("現金", "現金@2026-12", "銀行餘額"), ("新增月費", "新增月費@2026-12", "2026 第四季每月平均，不含開年半價"), ("淨留存", "淨留存@2026-12", "離開的算 0"), ("總留存", "總留存@2026-12", "不計擴張"),
                        ("沒有新客破紅線", "沒有新客破紅線", "照帳單日期排，看帳戶"), ("紅線", "紅線", "佩珊訂的最低現金"), ("門檻新增月費", "門檻新增月費", "Ch 34"), ("門檻續約率", "門檻續約率", "Ch 34")):
        u, v, _, _ = metrics.lookup(tag); put("公司." + k, v, u, how)
    P = pnl.product_pnl("不分攤")
    for k, n in (("排班", "排班"), ("出勤", "出勤"), ("徵才", "徵才"), ("AI", "AI 助理")): put(f"貢獻.{k}", P[n]["contribution"] / 6e4, "萬", "2026 下半年每月平均，收入－直接成本－研發")
    e = module("practice-e/facts.py").facts()
    for k, n in (("付費店", "店數.付費"), ("養得起一人", "店數.養得起一人"), ("縮成一人的貢獻", "縮成一人.貢獻"), ("關掉的打平", "關掉.打平")): v, u, how, _ = e[n]; put("出勤." + k, v, u, how)
    d = data.load("deals"); put("甲.輸給它", int((d.competitor == "人資套裝甲").sum()), "筆", "三年 121 筆結案的連鎖商機"); put("甲.電訪說原本就是人資系統", int((d.reason_by_customer == "對方原本就是人資系統").sum()), "通", "27 通電訪"); put("甲.進行中", int((d.result == "進行中").sum()), "筆", "還沒結案的連鎖商機，沒有記對手是誰")
    put("甲.連鎖占新客月費", chain_share() * 100, "%", "2026 年，不含開年半價"); put("甲.連鎖降兩成一年少收", mrr()["連鎖"] * .2 * 12 / 1e4, "萬", "現有連鎖，全年"); put("甲.全部免費每月少收", mrr()["全部"] / 1e4, "萬", "所有客戶的月費，含出勤")
    put("標單.月費", 26 * 1200 / 1e4, "萬", "26 店 × 1,200，M3"); put("標單.一年", 26 * 1200 * 12 / 1e4, "萬", "沒有折扣、沒有扣服務成本"); put("標單.稽核紀錄", items()["RM-14"][1][1] * WEEK, "萬", "RM-14 中估 8 人週 × 6.9")
    put("額度.原本", data.BUDGET, "萬", "Ch 1～40 用的額度"); put("額度.今年", BUDGET, "萬", "M1"); return T


def fact(name):
    """打平點現算：打平.診所漲13% → 最多可以走幾成；打平.連鎖降10% → 要多來幾成。沒有這個名字就丟 KeyError。"""
    if m := re.fullmatch(r"打平\.(單店|多店|連鎖|診所)(漲|降)(\d+)%", name):
        x = allowed(unit.snapshot()[m[1]]["arpa"], m[1], int(m[3]) / 100 * (1 if m[2] == "漲" else -1)); return abs(x) * 100, "%", "貢獻毛利相等，Ch 9"
    return facts()[name]


def show(v, u): return v if isinstance(v, str) else f"{v:,.{1 if u in ('萬', '個月') and abs(v) < 150 else 0}f} {u}"


def budget():
    print(f"[同一把尺] 一人週 {WEEK:.1f} 萬是本來就在付的薪水，其餘才是多花的現金；萬元")
    rows = [("示範的 600：B2 三段＋B9＋保留款", 600, 34), ("400：B2 前兩段＋B9＋保留款 165", 400, 20), ("400：B3 兩位業務＋B9＋保留款 15", 400, 2), ("400：B4＋B9＋保留款 115", 400, 25)]
    table([[n, w, k, f"{k * WEEK:.0f}", f"{w - k * WEEK:.0f}", f"{cash(w - k * WEEK)[11]:.0f}", f"{cash(w - k * WEEK, SLOW)[11]:.0f}"] for n, w, k in rows], ["", "額度", "人週", "薪水", "現金", "年底現金", "照第四季速度"])
    b = portfolio.bets(); b.loc["B5", ["annual_gm_low", "annual_gm_high"]] = [0, 238]                       # B5 的上限照 Ch 14、23 改過
    for x in (600, 400): r = portfolio.pick_rate(b, x); print(f"[{x} 萬的第一名] " + "；".join(f"{'＋'.join(c)} 投入 {k:.0f}、期望 {v:.0f}" for v, k, c in portfolio.best(b, x, top=3)) + "\n  入選率 " + "、".join(f"{k} {v:.0%}" for k, v in sorted(r.items(), key=lambda z: -z[1])))
    print(f"[78 其實是多少] 沒有徵才兩位 {CAP}；最快 {MOVE_FROM} 換手多 {moved(2, MOVE_FROM):.0f} → 最多 {CAP + moved(2, MOVE_FROM):.0f} 人週")


def rivals():
    f = facts(); print(f"[知道的] 結案 121 筆輸給甲 {f['甲.輸給它'][0]} 筆；電訪 27 通裡 {f['甲.電訪說原本就是人資系統'][0]} 通說原本就是人資系統；進行中 {f['甲.進行中'][0]} 筆，沒有記對手")
    print("[不知道的] 現有 954 家裡有幾家用甲算薪水：沒有這個欄位。甲還收不收別家的班表：公告沒寫")
    print("[甲的三種反應] 比例全是假設；年底現金，萬元，已扣掉多花的現金"); X = (0, 180, 262, 365); table([[f"多花 {x} 萬", *[f"{cash(x, c)[11]:.0f}" for c in ("照舊", *jia())], f"{cash(x, '反應大', None, (('遇缺不補', 4), ('廣告減三成', 4)))[11]:.0f}"] for x in X], ["", "照舊", "反應小", "反應中", "反應大", "反應大＋四月起兩項對策"])
    print(f"[如果主攻的不是連鎖] 二月起一家新連鎖都沒有，多花 172 萬時年底剩 {cash(172, LOST)[11]:.0f} 萬（照舊是 {cash(172)[11]:.0f}）。這是上限，實際不會掉到零")
    print("[如果跟降] 三月起，多花 262 萬，沒有算降價擋回多少客戶"); base = cash(262)
    for n, c in (("連鎖降兩成", ("連鎖", .2, 3)), ("連鎖免費", ("連鎖", 1, 3)), ("全部免費", ("全部", 1, 3))): p = cash(262, cut=c); k = np.where(p < 300)[0]; print(f"  {n}：年底現金少 {base[11] - p[11]:,.0f} 萬，" + (f"2027-{k[0] + 1:02d} 跌破 300 萬" if len(k) else "2027 年內沒有跌破 300 萬"))
    print(f"  對照：甲反應大而我們不跟，年底少 {base[11] - cash(262, '反應大')[11]:.0f} 萬")


def bid():
    f = facts(); print(f"[值多少] 一年月費 {f['標單.一年'][0]:.1f} 萬；稽核紀錄 {f['標單.稽核紀錄'][0]:.0f} 萬的工。勝率用全部結案的 29%，一年期望 {f['標單.一年'][0] * .29:.0f} 萬；只算分出勝負的 58%，{f['標單.一年'][0] * .58:.0f} 萬")
    K = commits(); care = ["RM-07", "RM-15"]; rows = []; NEED = {"C-01": "RM-01a", "C-02": "RM-02", "C-03": "RM-03", "C-04": "RM-13", "C-07": "RM-14"}
    for n, o in (("不投，匯出排最前", "01a 02 03 13"), ("投，匯出還是排最前", "01a 14 02 03 13"), ("投，匯出往後排", "02 03 14 01a 13")):
        o = ["RM-" + x for x in o.split()]; a, b = (simulate([*o, *care], stretch=x) for x in (1, 1.5)); cell = lambda i, d: f"{min(.99, chance(a, [i], d)):.0%}（{min(.99, chance(b, [i], d)):.0%}）" if i in o else "—"
        rows.append([n, *[cell(i, K[c]["due"]) for c, i in NEED.items()], cell("RM-01a", date(2027, 2, 26))])
    print(f"[投了會擠到誰] {CAP} 人週，含維運 9；期限前做完的機會，括號裡是每項都要一倍半人週"); table(rows, ["", *[f"{c} {K[c]['due']:%-m/%-d}" for c in NEED], "匯出 2/26"])


def plan(folder):
    from package import CASES, Package
    k = Package(folder); order, extra = k.work(); done = simulate([o[0] for o in order], extra, k.move()); slow = simulate([o[0] for o in order], extra, k.move(), 1.5); x = k.total()[2]
    print(f"[{k.dir.name}] 多花的現金 {x} 萬；年底現金 " + "、".join(f"{c} {cash(x, c.removeprefix('甲'), k.cut())[11]:.0f}" for c in (*CASES, SLOW, LOST)) + f"、甲反應大＋對策 {cash(x, '反應大', k.cut(), k.levers())[11]:.0f}")
    table([[i, *[ch25.date(np.quantile(v, q))[5:] if np.isfinite(np.quantile(v, q)) else "排不到" for q in (.5, .8, .95)]] for i, v in done.items()], ["", "五成", "八成", "九成五"])
    for c, w in k.ways().items():
        if w["kind"] == "交付" and not w["later"]: print(f"  {c} 靠 {'＋'.join(w['ids'])}，{w['day']} 前做完 {min(.99, chance(done, w['ids'], w['day'])):.0%}（每項都要一倍半人週：{min(.99, chance(slow, w['ids'], w['day'])):.0%}）")


if __name__ == "__main__":
    a = sys.argv[1:]; go = {"budget": budget, "jia": rivals, "bid": bid}
    if a and all(x in go for x in a): [go[x]() for x in a]
    elif a[:1] == ["plan"] and len(a) > 1:
        try: [plan(x) for x in a[1:]]
        except ValueError as e: sys.exit(f"算不出來：{e}")
    elif a[:1] == ["names"]:
        hit = {k: v for k, v in facts().items() if len(a) < 2 or a[1] in k}
        if not hit: sys.exit(f"沒有名稱含「{a[1]}」的數字")
        for k, (v, u, how) in hit.items(): print(f"  [{k} {show(v, u)}]  {how}")
        print("  [打平.診所漲13% …]  現算：區隔＋漲或降＋百分比")
    else: sys.exit(__doc__)
