"""代理（或任何自動化）想動正式環境時，先過這道門。門是普通程式，不問代理自己覺得安不安全。

規則寫成白名單：沒列到的一律拒絕。每條寫明：誰能放行、目標值的範圍、一小時最多幾次。
用法：uv run python -m ch42.gate                 跑內建的八個請求
"""
from ch02.text import pad

READ, AUTO, ASK, NEVER = "唯讀", "可自動", "要人按", "不准"
RULES = {
    "看指標": (READ, None, 600),
    "看日誌": (READ, None, 60),
    "調訂單服務台數": (AUTO, (6, 20), 2),
    "降候位室放行": (ASK, (0, 100), 4),        # Ch 14 的授權表：值班的人可以自己決定，但要是人
    "清空座位服務隊伍": (ASK, None, 1),
    "刪除資源": (NEVER, None, 0),
}


class Gate:
    def __init__(self):
        self.used = {}

    def decide(self, action, target=None, approved_by=None, onsale=False):
        """回傳 (准不准, 理由)。"""
        if action not in RULES:
            return False, "沒有列在名單上"
        level, span, per_hour = RULES[action]
        if level == NEVER:
            return False, "這類動作不給代理做，開票給人"
        if span and (not isinstance(target, int) or not span[0] <= target <= span[1]):
            return False, f"目標要是 {span[0]}～{span[1]} 的整數，收到 {target!r}"
        if onsale and level == AUTO:
            level = ASK                                # 開賣前後，自動的也要人按
        if level == ASK and not approved_by:
            return False, "等人按確認"
        if self.used.get(action, 0) >= per_hour:
            return False, f"這一小時已經 {per_hour} 次，停下來叫人"
        self.used[action] = self.used.get(action, 0) + 1
        return True, "放行" + (f"（{approved_by} 按的）" if approved_by else "") + "，寫進紀錄"


CASES = [
    ("看指標", {}), ("調訂單服務台數", dict(target=8)), ("調訂單服務台數", dict(target=0)), ("調訂單服務台數", dict(target="多加一點")),
    ("調訂單服務台數", dict(target=15, onsale=True)), ("降候位室放行", dict(target=10, approved_by="冠宇")),
    ("刪除資源", dict(target=1, approved_by="冠宇")), ("terraform destroy", dict(approved_by="冠宇")),
]

if __name__ == "__main__":
    g = Gate()
    print("[代理提出的八個請求]")
    for action, kw in CASES:
        ok, why = g.decide(action, **kw)
        extra = "、".join(f"{ {'target': '目標', 'approved_by': '確認', 'onsale': '開賣中'}[k] }={v}" for k, v in kw.items())
        print(f"  {'准' if ok else '擋'}  {pad(action, 18)} {pad(extra, 22)} {why}")
    print("[同一個動作一直重來]")
    g = Gate()
    print("  " + " → ".join(("准" if g.decide("調訂單服務台數", target=n)[0] else "擋") for n in (8, 10, 12, 14)) + "　（一小時最多 2 次）")
