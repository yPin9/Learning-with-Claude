"""「少一半工程師」：帳面上省多少、隨機少一半之後，有幾塊系統沒有人會。抽籤不是名單。"""
import random
from facts import BURN, CASH, W, after, gap
from freeze import AREAS, STAFF
from ellab.money import loaded_annual

r, N, K = random.Random(40), 20000, len(STAFF) // 2
save = sum(loaded_annual(p["monthly_salary"]) for p in STAFF) / W / len(STAFF) * K
z = sorted(after(set(r.sample([p["person_id"] for p in STAFF], K)))[0] for _ in range(N))
print(f"[帳面] {len(STAFF)} 位工程師少 {K} 位，一年少付約 {save:,.0f} 萬；十二月底的缺口 {gap(CASH) / W:,.0f} 萬")
print(f"  現金 {CASH / (BURN - save * W / 12):.1f} 個月（用十二月底的現金、收入不變、還沒扣資遣與預告期的錢）")
print(f"[系統] {len(AREAS)} 塊裡沒有人會的：中間 {z[N // 2]} 塊，九成落在 {z[N // 20]}～{z[-N // 20]} 塊；至少一塊的機會 {sum(x > 0 for x in z) / N:.0%}")
