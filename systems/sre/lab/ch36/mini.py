"""不需要叢集的部分：用迷你叢集看調和迴圈會做什麼、不會做什麼。"""
import random

from ch02.text import pad
from srelab.kube import Cluster


def rebuild():
    print("[刪掉一個] 期望 3 個，新的要 2 格時間才就緒")
    c = Cluster({"n1": 2000, "n2": 2000})
    c.apply("order", 3)
    c.tick(4)
    note = {-1: "平常", 0: "有人刪掉其中一個", 1: "發現少一個，補上", 3: "補好了。沒有人下過「重建」這個指令"}
    for t in range(-1, 4):
        if t == 0:
            c.pods.remove(c.of("order")[0])
        else:
            c.tick()
        s = c.state("order")
        print(f"  時間 {t:>2}　現有 {s['pods']}　就緒 {s['ready']}　{note.get(t, '')}")


def week(mode, seed=1, want=10, die=0.01, lost=0.1, dup=0.1):
    """一週，每分鐘有 1% 的機會死掉一個 Pod。回傳每天結束時的數量。"""
    rng, n, days = random.Random(seed), want, []
    for minute in range(1, 7 * 1440 + 1):
        if n and rng.random() < die:
            n -= 1
            luck = rng.random()
            if mode == "漏掉":
                n += luck >= lost
            elif mode == "重複":
                n += 1 + (luck < dup)
        if mode == "比對" and minute % 5 == 0:
            n = want
        if minute % 1440 == 0:
            days.append(n)
    return days


def edge_level():
    print("[通知會漏、會重複] 期望 10 個，一週，平均每 100 分鐘死一個")
    print(f"  {pad('補的方法', 38)}" + "".join(f"第{d}天 " for d in "1234567"))
    for mode, text in (("漏掉", "聽到「死了一個」才補；一成的通知漏掉"),
                       ("重複", "聽到「死了一個」才補；一成的通知重複"),
                       ("比對", "每 5 分鐘數一次，少幾個補幾個")):
        print(f"  {pad(text, 38)}" + "".join(f"{n:>4}  " for n in week(mode)))


def wrong_wish():
    print("[期望本身是錯的] 控制器全都照做")
    rows = []
    c = Cluster({"n1": 2000, "n2": 2000})
    c.apply("order", 3), c.tick(4)
    c.apply("order", 3, version="v2", broken=("v2",)), c.tick(60)
    rows.append(("新版永遠起不來", c))
    c = Cluster({"n1": 2000, "n2": 2000})
    c.apply("order", 3, cpu=1500), c.tick(60)
    rows.append(("每個要 1.5 顆 CPU，兩台各 2 顆", c))
    c = Cluster({"n1": 2000, "n2": 2000})
    c.apply("order", 3), c.tick(4)
    c.apply("order", 0), c.tick(1)
    rows.append(("份數打成 0", c))
    for name, c in rows:
        s = c.state("order")
        print(f"  {pad(name, 32)}期望 {s['want']}　現有 {s['pods']}　就緒 {s['ready']}　沒地方放 {s['pending']}　"
              f"過了 {c.tick_no} 格時間")


def fight(minutes=60, every=10, both=True):
    """自動擴充想要 6 個；另一個程式每 every 分鐘把檔案裡的 2 個套用一次。回傳 (砍掉幾個, 就緒不到 6 個的分鐘數)。"""
    c = Cluster({"n1": 4000, "n2": 4000})
    c.apply("order", 6), c.tick(5)
    c.events.clear()
    short = 0
    for m in range(1, minutes + 1):
        c.apply("order", 2 if both and m % every == 0 else 6)
        c.tick()
        short += c.ready("order") < 6
    return sum("刪除" in e for _, e in c.events), short


def two_hands():
    print("[兩隻手管同一個數字] 一小時；自動擴充要 6 個，部署檔寫 2 個、每 10 分鐘套用一次")
    for name, both in (("兩個都寫份數", True), ("部署檔不寫份數", False)):
        killed, short = fight(both=both)
        print(f"  {pad(name, 18)}砍掉 {killed:>2} 個 Pod，{short:>2} 分鐘就緒不到 6 個")


if __name__ == "__main__":
    rebuild(), edge_level(), wrong_wish(), two_hands()
