"""「等 5 分鐘再放開」和「看到隊伍清空再放開」差多少？這裡只降入口，不清隊伍。"""
from ch20.shop import LATE, Shop


def after(queue, minutes=None, limit=600):
    """降到 10%，等固定時間（或等隊伍降到門檻以下）再全開。回傳 (等了幾分鐘, 全開 5 分鐘後的成功率)。"""
    s = Shop(queue=queue)
    s.release, waited = 10, 0
    while (s.queue > LATE if minutes is None else waited < minutes) and waited < limit:
        s.tick(60)
        waited += 1
    s.release = 100
    s.tick(300)
    return waited, s.ok()


def main():
    print("開始時隊伍　　等 5 分鐘再放開　　等 30 分鐘再放開　　等隊伍低於 800 筆再放開")
    for q in (5_000, 50_000, 312_000):
        a, b, (t, c) = after(q, 5)[1], after(q, 30)[1], after(q)
        print(f"{q:8,} 筆　　成功率 {a:3}%　　　　成功率 {b:3}%　　　　　等了 {t:3} 分鐘，成功率 {c}%")


if __name__ == "__main__":
    main()
