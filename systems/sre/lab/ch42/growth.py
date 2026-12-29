"""主辦單位變多時，雜務怎麼長？三種處理：不動、照開發能力一季做一點、只做最前面兩項。全部是假設下的算式。"""
from ch02.text import pad
from ch42.rank import DAY, UPKEEP, load, payback

RATE = 1.5                           # 主辦單位、場次、訂單、資料量每年都變 1.5 倍（假設）
FULL = 40 * 0.25                     # 一個人每週最多拿四分之一的時間做雜務（本章的上限）
LEFT = {"改設計": 0.0, "自助": 0.15, "自動化": 0.1}      # 做完之後還剩多少手動（假設）
HOW = {"清理 CPU 告警": "改設計", "幫主辦單位改座位圖": "自助", "補發票券信": "自助", "手動退款": "自動化",
       "開賣前手動調高機器數": "自動化", "重跑失敗的夜間報表": "改設計", "開賣中盯著儀表板": "改設計",
       "新場館建立帳號與網路": "自動化", "換憑證": "自動化"}
FIRST = ("開賣前手動調高機器數", "換憑證")      # 錯一次的代價太大，不看回本
DAYS_PER_QUARTER = 15                # 假設：每季撥 15 個工作天專門消滅雜務


def hours(t, year):
    return t["hours"] * (1 if t["grows"] == "網域數" else RATE ** year)


def total(T, year, done):
    """done：{雜務: 做法}。做完的留下一點手動，再加維護時間（換算成每週）。"""
    return sum(hours(t, year) * (LEFT[done[t["task"]]] if t["task"] in done else 1)
               + (t["days"] * DAY * UPKEEP / 52 if t["task"] in done else 0) for t in T)


def plan(T, budget):
    """先做「錯一次很貴」的，其餘照回本順序。回傳每一季結束時做完哪些。"""
    queue, bank, done, out = sorted(T, key=lambda t: (t["task"] not in FIRST, payback(t))), 0, {}, []
    for _ in range(12):
        bank += budget
        while queue and queue[0]["days"] <= bank:
            t = queue.pop(0)
            bank -= t["days"]
            done[t["task"]] = HOW[t["task"]]
        out.append(dict(done))
    return out


if __name__ == "__main__":
    T = load()
    steady = plan(T, DAYS_PER_QUARTER)
    print(f"[每週幾小時雜務] 每年變成 {RATE} 倍，三年後是現在的 {RATE ** 3:.1f} 倍")
    print("  做法                              現在  一年後  兩年後  三年後   三年後要幾個人分攤")
    cases = [("什麼都不做", [{}] * 12), ("只做第一季那幾項，然後停手", [steady[0]] * 12), (f"每季固定撥 {DAYS_PER_QUARTER} 天，做到完", steady)]
    for name, by_q in cases:
        v = [total(T, y, by_q[y * 4 - 1] if y else {}) for y in range(4)]
        print(f"  {pad(name, 32)}" + "".join(f"{x:6.1f}  " for x in v) + f"{v[3] / FULL:8.1f}")
    print("[每季固定撥的那一列，做完的順序]")
    before = {}
    for q, d in enumerate(steady, 1):
        new = [f"{k}（{v}）" for k, v in d.items() if k not in before]
        if new:
            print(f"  第 {q} 季　" + "、".join(new))
        before = d
    print(f"  全部做完要 {sum(t['days'] for t in T):.0f} 天")
