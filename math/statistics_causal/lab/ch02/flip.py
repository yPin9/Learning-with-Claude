"""P(A|B) 和 P(B|A)：用持卡人資料算兩個方向。"""
from common import txt, world

df, _ = world.card_observational()
card, heavy = df.card == 1, df.orders_pre >= 2  # 辦卡前四週點了 2 單以上，叫常客
both, n = (card & heavy).sum(), len(df)
print(txt.table([["有卡", f"{both:,}", f"{(card & ~heavy).sum():,}", f"{card.sum():,}"],
                 ["沒有卡", f"{(~card & heavy).sum():,}", f"{(~card & ~heavy).sum():,}", f"{(~card).sum():,}"],
                 ["合計", f"{heavy.sum():,}", f"{(~heavy).sum():,}", f"{n:,}"]], ["", "常客", "不是常客", "合計"]))
print(f"有卡的人裡，常客占     {both:,} ÷ {card.sum():,} = {100 * both / card.sum():.0f}%")
print(f"常客裡，有卡的人占     {both:,} ÷ {heavy.sum():,} = {100 * both / heavy.sum():.0f}%")
print(f"兩個方向差 {heavy.sum() / card.sum():.2f} 倍，正好是 常客人數 ÷ 有卡人數 = {heavy.sum():,} ÷ {card.sum():,}")
