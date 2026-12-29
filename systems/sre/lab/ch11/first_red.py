"""每個訊號什麼時候第一次越線。前四個用當天的資料算，後三個取自聊天室。"""
from ch02.text import pad
from ch11.model import CAPACITY, series


def first(data, cond):
    """第一次成立的時間；從來沒有成立就明講。"""
    return next((t for t, m in data.items() if cond(m)), "沒有越線")


def main():
    d = series()
    rows = [(first(d, lambda m: m["ok"] is not None and m["ok"] < 0.99), "訂單成功率低於 99%", "沒有"),
            (first(d, lambda m: m["amp"] > 1.5), "每筆訂單打座位服務超過 1.5 次", "沒有"),
            (first(d, lambda m: m["seat"] > CAPACITY), "座位服務收到的超過做得完的", "沒有"),
            (first(d, lambda m: m["queue"] > CAPACITY), "座位服務排隊超過一分鐘的工作", "沒有"),
            ("12:03", "雅筑在聊天室問「正常嗎？」", "—"), ("12:09", "告警：訂單錯誤率 10 分鐘平均", "有"),
            ("12:11", "告警：座位服務 CPU 超過 80%", "有")]
    print("[誰先變紅] 12:12 冠宇接手")
    print("  " + pad("時間", 8) + pad("訊號", 34) + "當天的畫面上")
    for t, what, shown in sorted(rows, key=lambda r: r[0]):
        print("  " + pad(t, 8) + pad(what, 34) + shown)
    print("[加機器之後] 12:17 訂單服務加到兩倍")
    print("  " + pad("時間", 8) + pad("訂單／分", 10, True) + pad("打座位／分", 12, True) + pad("放大", 8, True) + pad("隊伍", 10, True))
    for t in ("12:15", "12:16", "12:17", "12:18", "12:19"):
        m = d[t]
        print("  " + pad(t, 8) + pad(f"{m['offered']:,.0f}", 10, True) + pad(f"{m['seat']:,.0f}", 12, True)
              + pad(f"{m['amp']:.1f}", 8, True) + pad(f"{m['queue']:,.0f}", 10, True))


if __name__ == "__main__":
    main()
