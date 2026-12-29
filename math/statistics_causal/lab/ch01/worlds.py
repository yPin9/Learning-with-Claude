"""把兩個平行世界的同一批人攤開來看（只有資料工廠做得到）。"""
from common import txt, world

df, truth = world.card_observational()
h = truth.hidden
pick = [i for want in (1, 0) for i in df.index[df.card == want][:3]]
rows = []
for i in pick:
    y0, y1, c = h.y0[i], h.y1[i], df.card[i]
    rows.append([f"#{df.user[i]}", "有" if c else "無", f"（{y0}）" if c else f"{y0}", f"{y1}" if c else f"（{y1}）", f"（{y1 - y0:+d}）"])
print(txt.table(rows, ["使用者", "卡", "沒有卡時的單數", "有卡時的單數", "卡的效果"]))
print("括號裡的數字，真實世界的資料表上永遠是空白")
