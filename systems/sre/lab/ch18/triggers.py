"""一年 26 起，哪些要開完整檢討？比較幾種門檻，看各要開幾次、漏掉什麼。"""
from collections import Counter

from ch02.text import pad
from srelab.data import rows

# 人工標記：金錢或資料出錯。依據是 incidents.csv 的標題
MONEY = {"INC-10": "重複退款 412 筆", "INC-16": "備份失敗 19 天", "INC-21": "付款成功卻顯示失敗"}
WHY = {
    "SEV1": lambda r: r["severity"] == "SEV1",
    "金錢或資料出錯": lambda r: r["id"] in MONEY,
    "入場驗票中斷": lambda r: r["journey"] == "gate",
    "客戶比我們先發現": lambda r: r["detected_by"] == "customer",
}


def main():
    inc = rows("incidents")
    assert set(MONEY) <= {r["id"] for r in inc}
    had = {r["incident"] for r in rows("actions")}
    print(f"[現在怎麼做] {len(inc)} 起裡，{len(had)} 起有行動項；沒有的是 "
          + "、".join(r["id"] for r in inc if r["id"] not in had))
    full = {r["id"]: [k for k, f in WHY.items() if f(r)] for r in inc}
    print("[換成四條門檻，任何一條成立就開完整檢討]")
    for k in WHY:
        mine = [i for i, w in full.items() if k in w]
        only = [i for i, w in full.items() if w == [k]]
        print("  " + pad(k, 18) + f"{len(mine):2} 起，只靠這一條才抓到的 {len(only)} 起" + (f"：{'、'.join(only)}" if only else ""))
    yes = [i for i, w in full.items() if w]
    rest = [r for r in inc if not full[r["id"]]]
    print(f"  合計 {len(yes)} 起（平均一個月 {len(yes) / 12:.1f} 起），其餘 {len(rest)} 起寫半頁紀錄")
    month = Counter(r["start"][:7] for r in inc if full[r["id"]])
    print(f"  最多的一個月 {max(month.values())} 起：" + "、".join(m for m, n in month.items() if n == max(month.values())))
    print("[只看嚴重度會怎樣] 只檢討 SEV1："
          f"{sum(r['severity'] == 'SEV1' for r in inc)} 起，漏掉 " + "、".join(f"{k}（{v}）" for k, v in MONEY.items()))
    print("[其餘的] " + "、".join(f"{r['id']} {r['severity']}" for r in rest))


if __name__ == "__main__":
    main()
