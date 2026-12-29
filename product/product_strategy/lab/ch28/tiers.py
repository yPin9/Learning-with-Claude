"""上半年要推出的東西各用多大的陣仗，以及客服一次接得住幾家。時數與來信比例都是假設。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch07"))
from stores import live
from pslib import data
from pslib.fmt import table

HOURS = {"小": 4, "中": 45, "大": 160}                  # 每次上市，工程以外的準備時數（假設：行銷、客服、業務、帳務合計）
FREE = 2 * 12 + 5 * 6 + 2 * 8                           # 每週擠得出來的時數：行銷 2 人各 12、客服 5 人各 6、導入 2 人各 8（假設）
now = live(); chain = int((now.segment == "連鎖").sum())
ai = data.load("ai_usage"); ai = ai[ai.month == data.LAST].customer_id; ai_chain = int((now.index.isin(ai) & (now.segment == "連鎖")).sum())
# 名稱、影響幾家（None＝沒有紀錄）、客戶要不要改做法、會不會動到帳單或薪水
ITEMS = [("工時上限提醒", chain, False, False), ("多店班表總覽", chain, False, False), ("主管核准換班", chain, True, False),
         ("薪資檔匯出（第一家）", None, True, True), ("AI 用量預覽帳單", ai_chain, False, True), ("連鎖 AI 加購收費", ai_chain, True, True)]


def tier(n, change, money):
    """兩個問題決定大小：要不要改做法、會不會碰到錢。家數只用來決定分幾批。"""
    return "大" if change and money else "中" if change or money else "小"


t = [(name, n, c, m, tier(n, c, m)) for name, n, c, m in ITEMS]
print("[陣仗] 小＝更新紀錄加一行字；中＝指定對象、教學、客服先練過；大＝逐家談、對帳、可以退回")
table([[name, "不知道" if n is None else n, "要" if c else "不用", "會" if m else "不會", k, HOURS[k]] for name, n, c, m, k in t], ["", "影響幾家", "改做法", "碰到錢", "陣仗", "準備時數"])
plan = sum(HOURS[x[-1]] for x in t); loud = HOURS["大"] * len(t)
print(f"[加起來] 照大小分 {plan} 小時；六個都用最大陣仗 {loud} 小時；每週擠得出 {FREE} 小時 → {plan / FREE:.0f} 週 對 {loud / FREE:.0f} 週")
print("[一次通知幾家] 客服每週能多接 30 小時（假設），每家來信平均處理 40 分鐘")
ALL = len(now); cap = 5 * 6 * 60 / 40
table([[f"{r:.0%} 的客戶會來問", f"{cap / r:,.0f} 家", f"{chain * r / cap:.1f} 週", f"{ALL * r / cap:.1f} 週"] for r in (.05, .15, .40)], ["", "一週接得住", f"通知 {chain} 家連鎖", f"通知全部 {ALL} 家"])
