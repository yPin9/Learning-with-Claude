"""跨時區問答：來回幾次、每天重疊幾小時，決定一件事要拖幾天。

假設：兩邊都是當地 9～18 點上班；看到問題後要一個上班小時才答得出來；週一 10 點提問，不碰週末。
"""
def reply(t, shift):
    """t 是台北時間的小時數；shift 是對方慢幾小時。回傳一個上班小時之後的時間。"""
    left = 1.0
    while left > 0:
        local = (t - shift) % 24
        if 9 <= local < 18:
            step = min(left, 18 - local); t += step; left -= step
        else:
            t += (9 - local) % 24
    return t


def done(rounds, shift):
    t = 10.0
    for _ in range(rounds):
        t = reply(t, shift)                      # 對方回答
        t = reply(t, 0) if _ < rounds - 1 else t # 我們再問下一題
    return t - 10.0


if __name__ == "__main__":
    print("[從提問到拿到最後一個答案]")
    print("  時差（重疊）　來回 1 次　來回 3 次　來回 5 次")
    for shift in (0, 5, 8, 12):
        overlap = max(0, 9 - shift)
        print(f"  {shift:>2} 小時（{overlap}）　" + "　".join(f"{done(r, shift):>5.0f} 小時" for r in (1, 3, 5)))
