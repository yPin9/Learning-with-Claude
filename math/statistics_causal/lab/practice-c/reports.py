"""印出十份報告：團隊自己寫的那句話，和簡報上的數字。這裡的算法就是各團隊用的算法，有對有錯。"""
import sys

from factory import WORLDS, est, np, report, txt


def raw(df, P):
    """簡報怎麼算就怎麼算：表上有幾列就當有幾份資料。回傳 (列數舊, 列數新, Est)。"""
    if P["segment"]:
        df = df[df[P["segment"][0]] == P["segment"][1]]
    a, b = (df[df.arm == i] for i in (0, 1))
    if P["metric"] == "每人單數":
        return len(a), len(b), est.diff(a.orders, b.orders)
    return len(a), len(b), est.diff_prop(a.orders.sum(), a.sessions.sum(), b.orders.sum(), b.sessions.sum())


LINES = {
    "甲": "和舊版沒有差別（p={p:.2f}），也就是沒有變差。設計語言比較一致，建議上線",
    "乙": "第 {day} 天就已經整段超過打平點，不用再等，建議上線",
    "丙": "整段超過打平點，建議上線",
    "丁": "{tries:,} 次結帳，樣本非常夠。整段超過打平點，建議上線",
    "戊": "提升 {rel:.0%}。人少所以還不顯著，但方向很清楚，建議上線",
    "己": "本季漲最多的一個，建議上線。進線多了一點，客服說還撐得住",
    "庚": "整段超過打平點，建議上線",
    "辛": "全部的人看不太出來，但第 {area} 區非常明顯，建議先在第 {area} 區上線",
    "壬": "整段超過打平點，建議上線",
    "癸": "將近 {rows:.0f} 萬筆紀錄，整段超過打平點，建議上線",
}


def main():
    rows = []
    for k, (title, _, _) in WORLDS.items():
        df, P = report(k)
        n0, n1, e = raw(df, P)
        unit, u = (100, "點") if P["metric"] == "結帳成功率" else (1, "單")
        rows.append([f"{k} {title}", f"{n0:,}", f"{n1:,}", f"{unit * e.est:+.3f}", f"{unit * e.lo:+.3f}", f"{unit * e.hi:+.3f}", f"{unit * P['breakeven']:.2f} {u}"])
        say = LINES[k].format(p=e.p, day=P["looked"][-1], tries=int(df.sessions.sum()), rel=e.est / df.orders[df.arm == 0].mean(),
                              area=(P["segment"] or (0, 0))[1], rows=len(df) / 10_000)
        print(f"{k}「{title}」　{say}")
    print("\n" + txt.table(rows, ["簡報上的數字", "舊版列數", "新版列數", "新版 − 舊版", "下緣", "上緣", "打平點"]))


if __name__ == "__main__":
    sys.exit(main())
