"""不需要叢集：請求寫多少，決定要幾個節點、平常閒置多少、開賣時每個 Pod 拿到幾成。

本章假設：14 個 Pod（訂單 6、座位 8），每個開賣時要 1 顆 CPU、平日 0.18 顆；一個節點 4 顆。
"""
from ch02.text import pad
from srelab.kube import Cluster

PODS, SALE, DAY, NODE = 14, 1000, 180, 4000


def nodes_for(cpu, pods=PODS):
    """放得下所有 Pod 的最少節點數。"""
    n = 1
    while True:
        c = place(cpu, pods, n)
        if c.state("app")["pending"] == 0:
            return n, c
        n += 1


def place(cpu, pods, n):
    assert cpu <= NODE, "一個 Pod 要的比一個節點還大，加幾台都放不下"
    c = Cluster({f"n{i}": NODE for i in range(1, n + 1)})
    c.apply("app", pods, cpu=cpu)
    c.tick(3)
    return c


def share(c, need):
    """最擠的節點上，每個 Pod 拿得到需要量的幾成（都沒有設上限、大家一樣忙）。"""
    most = max(sum(p.node == n for p in c.pods) for n in c.nodes)
    return min(1, NODE / (most * need))


def table():
    print(f"[請求寫多少] {PODS} 個 Pod，平日各用 0.18 顆 CPU，開賣時各要 1 顆；節點 4 顆")
    print("  " + pad("請求", 32) + "節點　帳面占用　平日真的用　開賣時拿到需要的幾成")
    for cpu, text in ((250, "0.25 顆（平日平均多留四成）"), (500, "0.5 顆"), (1000, "1 顆（開賣時的用量）"), (1500, "1.5 顆（再多留五成，保險）")):
        n, c = nodes_for(cpu)
        print("  " + pad(text, 32) + f"{n:>3}　{PODS * cpu / n / NODE:>7.0%}　{PODS * DAY / n / NODE:>8.0%}　　{share(c, SALE):>8.0%}")


def full_but_idle():
    c = place(1000, 17, 4)
    s = c.state("app")
    print(f"[滿了，也很閒] 請求 1 顆、4 個節點、要放 17 個：放進 {s['pods'] - s['pending']} 個，{s['pending']} 個沒地方放；"
          f"平日真正的用量 {(s['pods'] - s['pending']) * DAY / 4 / NODE:.0%}")


def by_count():
    print("[改份數，不改請求] 請求固定 1 顆（合計用量不變）")
    for text, pods in (("平日 6 個", 6), ("開賣前調到 15 個", 15)):
        n, _ = nodes_for(1000, pods)
        print(f"  {pad(text, 20)}{n} 個節點")


if __name__ == "__main__":
    table(), full_but_idle(), by_count()
