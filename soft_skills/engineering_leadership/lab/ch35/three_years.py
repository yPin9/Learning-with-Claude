"""客戶班表匯入，三年的帳：同一件事，五種找人的方式。全部參數都是假設，請換成你自己的。
兩種看法並排：公司多流出多少現金；自己的人花掉多少人日。"""
DAY = 7_770                 # 自己人的一個人日（Ch 32：平均人力成本 ÷ 220 個工作天）
W = 1e4
V = 30                      # 一年新增或大改幾種客戶格式

# 每種做法：一次性的現金、每年固定現金、每種格式的現金（元）；自己人：一次性、每年、每種格式、三年後收回來（人日）
OPTIONS = {
    "自己的人做":     dict(cash0=0,       cash_y=0,         cash_v=0,      own0=0,  own_y=40, own_v=4,   back=0),
    "外包，按件驗收":  dict(cash0=0,       cash_y=480_000,   cash_v=60_000, own0=35, own_y=20, own_v=1.5, back=25),
    "派遣一位":       dict(cash0=0,       cash_y=1_680_000, cash_v=0,      own0=40, own_y=30, own_v=.5,  back=20),
    "買匯入工具":     dict(cash0=0,       cash_y=600_000,   cash_v=0,      own0=40, own_y=20, own_v=1.5, back=30),
    "多請一位 E3":    dict(cash0=300_000, cash_y=1_500_000, cash_v=0,      own0=60, own_y=15, own_v=0,   back=0),
}


def account(o, v=V, years=3):
    cash = o["cash0"] + years * (o["cash_y"] + v * o["cash_v"])
    own = o["own0"] + years * (o["own_y"] + v * o["own_v"]) + o["back"]
    return cash, own


def total(o, v=V, day=DAY):
    cash, own = account(o, v)
    return cash + own * day


def flip(a, b, values, f):
    """values 由小到大，回傳第一個讓 b 比 a 便宜的值；整段都沒有就回傳 None。"""
    return next((x for x in values if f(b, x) < f(a, x)), None)


if __name__ == "__main__":
    print(f"[三年，每年 {V} 種格式]   多流出的現金   自己人花掉    折成錢合計")
    for n, o in OPTIONS.items():
        c, d = account(o)
        print(f"  {n:8s}　　　　{c/W:6,.0f} 萬      {d:4.0f} 人日     {total(o)/W:6,.0f} 萬")
    own = account(OPTIONS["自己的人做"])[1]
    print("[換回一個人日，多付多少現金]")
    for n, o in OPTIONS.items():
        c, d = account(o)
        if c:
            print(f"  {n:8s}　騰出 {own-d:4.0f} 人日｜每騰出一個人日付 {c/(own-d):,.0f} 元" if d < own else f"  {n}　沒有騰出時間")
    base, out, buy = (OPTIONS[k] for k in ("自己的人做", "外包，按件驗收", "買匯入工具"))
    print("[答案在哪裡翻過來]（折成錢合計）")
    print(f"  一年幾種格式以上，買工具比自己做便宜：{flip(base, buy, range(1, 201), total)}")
    print(f"  一年幾種格式以上，外包比自己做便宜：{flip(base, out, range(1, 501), total) or '500 種以內都沒有'}")
    print(f"  外包每件 6 萬，要降到多少才和自己做一樣：{next(p for p in range(60_000, -1, -1000) if total(dict(out, cash_v=p)) <= total(base)) if total(dict(out, cash_v=0)) <= total(base) else '降到 0 元也不夠'}")
    hot = next(x for x in range(DAY, 100_001, 10) if total(out, day=x) < total(base, day=x))
    print(f"  自己人的一個人日值多少以上，外包才划算：{hot:,} 元（薪水算 {DAY:,} 元）")
    print("[自己做一種格式要幾天，答案就跟著變]")
    for d in (2, 3, 4, 5, 6):
        now = dict(base, own_v=d)
        print(f"  {d} 天：自己做 {total(now)/W:4.0f} 萬｜買工具 {total(buy)/W:.0f} 萬｜外包 {total(out)/W:.0f} 萬 → {min((total(now), '自己做'), (total(buy), '買工具'), (total(out), '外包'))[1]}")
    print("[外包的隱形成本] 自己人花掉的，折成合約金額的幾成")
    c, d = account(out)
    start, run, back = out["own0"], 3 * (out["own_y"] + V * out["own_v"]), out["back"]
    print(f"  合約三年 {c/W:,.0f} 萬｜交接 {start}、管理與審查 {run:.0f}、收回 {back} 人日，共 {d:.0f} 人日＝{d*DAY/W:,.0f} 萬＝{d*DAY/c:.0%}")
