"""開工前拿得到的資料：成本表、流量、歷史效果、上一個 14 天的樣子。標準差要自己算。"""
from factory import ARRIVE, COSTS, MARGIN, MAX_SHARE, PAST, PEOPLE, history, txt

print("[成本]")
print(txt.table([[n, f"{v:,}"] for n, v, _ in COSTS], ["項目", "NT$"]))
print(f"  每一單毛利 NT${MARGIN}；沒有免運卡的活躍使用者 {PEOPLE:,} 人")
print(f"[流量] 這個月最多借到 {100 * MAX_SHARE:.0f}%，兩組合計；開放幾天，借到的人累計進來幾成")
print(txt.table([["進來"] + [f"{100 * v:.1f}%" for v in ARRIVE.values()]], [""] + [f"{d} 天" for d in ARRIVE]))
print("[過去 12 個介面改動，重新量過的效果（單／人／14 天）]")
print("  " + "  ".join(f"{v:+.3f}" for v in PAST))
df = history()
print(f"[上一個 14 天] {len(df):,} 人，全部是舊版。前五列：")
print(txt.table([["" if v != v else f"{v:,.0f}" for v in r] for r in df.head(5).to_numpy()], ["使用者", "打開結帳頁", "完成單數", "金額", "進線"]))
print("  各欄空值的比例：" + "、".join(f"{n} {100 * df[c].isna().mean():.0f}%" for n, c in (("打開結帳頁", "checkouts"), ("完成單數", "orders"), ("金額", "spend"), ("進線", "ticket"))))
