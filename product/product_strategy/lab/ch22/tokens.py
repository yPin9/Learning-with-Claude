"""一份草稿的成本是怎麼來的，以及換一個單價會差多少。官方價目另外查，這裡的對照價寫死並附日期。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import table

u = data.load("ai_usage"); u = u[u.month == data.LAST]; c = data.customers().set_index("customer_id"); u["seg"] = c.segment.reindex(u.customer_id).to_numpy()
def cost(q, pin, pout):
    if pin <= 0 or pout <= 0: raise ValueError("單價要大於 0；免費試用額度不是單價")
    return (q.input_tokens.sum() * pin + q.output_tokens.sum() * pout) / 1e6 * data.TWD
print("[一份草稿] 平均 token 與成本"); rows = []
for name, q in [("連鎖", u[u.seg == "連鎖"]), ("其他三群", u[u.seg != "連鎖"])]:
    n = q.requests.sum(); i, o = q.input_tokens.sum() / n, q.output_tokens.sum() / n; a, b = i * data.AI_USD_IN / 1e6 * data.TWD, o * data.AI_USD_OUT / 1e6 * data.TWD
    rows.append([name, f"{i:,.0f}", f"{o:,.0f}", f"{a:.2f} 元", f"{b:.2f} 元", f"{a + b:.2f} 元", f"{b / (a + b):.0%}"])
table(rows, ["", "輸入", "輸出", "輸入的錢", "輸出的錢", "合計", "輸出占"])
base = cost(u, data.AI_USD_IN, data.AI_USD_OUT); print("[同樣的用量，換一個單價] 每百萬 token 美元；品質、token 數都假設不變")
table([[n, f"{a}／{b}", f"{cost(u, a, b):,.0f}", f"{cost(u, a, b) / base:.2f} 倍"] for n, a, b in [("案例假設", data.AI_USD_IN, data.AI_USD_OUT), ("價目頁上最便宜的一款", .10, .50), ("價目頁上最貴的一款", 8, 40)]], ["", "輸入／輸出", "一個月（元）", "和假設比"])
try: cost(u, 0, 15)
except ValueError as e: print(f"[弄壞它] 輸入單價填 0：{e}")
