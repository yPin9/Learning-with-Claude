"""會自動調台數的程式，被自己昨天沒做完的工作蓋掉。每一步的先後是寫死的，跑幾次都一樣。

劇情（虛構）：週五 11:00 有一筆「調到 15 台」；前一晚「調回 6 台」的工作因為雲端介面太慢，一直重試，
剛好在 11:58 重試成功。12:00 開賣。四種寫法，差在它動手前看什麼。
"""
from ch02.text import pad


class Cloud:
    """雲端那一邊：台數，以及最後一次是照第幾版計畫改的。"""

    def __init__(self):
        self.machines, self.version = 6, 0

    def put(self, n, version, only_newer=False):
        if only_newer and version <= self.version:
            return "拒絕：比現在的計畫舊"
        self.machines, self.version = n, version
        return f"改成 {n} 台"


GUARDS = {
    "什麼都不看": dict(),
    "開始時看一次版本": dict(check_at_start=True),
    "寫入的那一刻才比版本": dict(only_newer=True),
    "版本＋開賣前後的最低台數": dict(only_newer=True, floor=True),
}


def friday(check_at_start=False, only_newer=False, floor=False, wrong_plan=False):
    """回傳 [(時間, 發生什麼)] 與 12:00 的台數。wrong_plan：連計畫本身都算錯，寫成 0 台。"""
    cloud, log = Cloud(), []

    def write(when, who, n, version):
        if floor and n < 15 and "10:30" <= when <= "13:30":
            log.append((when, f"{who}：拒絕，開賣前後不准低於 15 台；叫人"))
        else:
            log.append((when, f"{who}：{cloud.put(n, version, only_newer)}"))

    # 週四 22:00，甲開始做第 7 版（調回 6 台）。這一刻它確實是最新的，檢查會過
    ok = not check_at_start or 7 > cloud.version
    log.append(("22:00", "甲：拿到第 7 版（6 台），" + ("檢查過，是最新的，" if check_at_start else "") + "雲端太慢，重試中"))
    write("11:00", "乙：第 8 版", 15, 8)
    if ok:
        write("11:58", "甲：第 7 版終於送出去", 6, 7)
    if wrong_plan:
        write("11:59", "乙：第 9 版（算錯，0 台）", 0, 9)
    return log, cloud.machines


if __name__ == "__main__":
    print("[週五 12:00 開賣，應該有 15 台]")
    for name, kw in GUARDS.items():
        log, n = friday(**kw)
        print(f"  {name} → 開賣時 {n} 台")
        for when, what in log[1:]:
            print(f"      {when}　{what}")
    print("[如果連新的計畫都算錯，寫成 0 台]")
    for name, kw in GUARDS.items():
        print(f"  {pad(name, 26)} 開賣時 {friday(wrong_plan=True, **kw)[1]} 台")
