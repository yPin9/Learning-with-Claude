"""拿掉預先勾選的加購（BL-12），一年的帳怎麼算。標「假設」的參數都要換成自己的資料。"""
import csv

REVENUE, PRICE = 30_000, 600                     # BL-12 備註的每月加購收入；upgrade.html 的定價
FEE, TICKET, DAY = 12_000, 180, 8_000            # 案例設定：租戶月費、客服單成本、工程人日
t = [r for r in csv.DictReader(open("data/support_tickets.csv", encoding="utf-8")) if r["ux_id"] == "UX-15"]
print(f"[現況] 加購約 {REVENUE // PRICE} 筆；三個月 UX-15 客服單 {len(t)} 張，來自 {len({r['tenant'] for r in t})} 家")
print(f"  客服成本每月 NT${len(t) * TICKET / 3:,.0f}；一家租戶的月費等於 {FEE // PRICE} 筆加購")

# 一年內平均分散地少流失 n 家：越早留住的，付費的月份越多，合計 n × 月費 × (12+11+…+1)/12
kept_year = FEE * sum(range(1, 13)) / 12
save = len(t) * TICKET / 3 * 12 - 1 * DAY        # 省下的客服單，扣掉 BL-12 的 1 人日
print("\n[一年的淨影響，NT$]  列：知情後仍願意加購的比例（假設）；欄：一年少流失幾家（假設）")
print("  願意加購    少賺的加購" + "".join(f"{n:>11} 家" for n in (0, 1, 3, 6)) + "    打平要少流失")
for q in (0.10, 0.30, 0.44, 0.80):
    loss = REVENUE * 12 * (1 - q)
    print(f"  {q:>6.0%}  {-loss:>14,.0f}" + "".join(f"{n * kept_year - loss + save:>13,.0f}" for n in (0, 1, 3, 6)) + f"{(loss - save) / kept_year:>12.1f} 家")
print(f"\n[另一面] 如果有客戶要求退還過去 12 個月不知情的加購，最多 NT${REVENUE * 12:,}（50 筆全退）")
