"""一台一台換節點，Pod 要很久才暖機完。模擬：有沒有 PDB，差在哪裡。不需要叢集。"""
import sys
from collections import Counter

from ch02.text import pad


def wave(nodes=8, pods=24, warm=25, swap=4, limit=None):
    """每分鐘走一步。warm＝暖機幾分鐘，swap＝排空後換好一台要幾分鐘，limit＝PDB 最多少幾份（None 就是沒有 PDB）。

    回傳 (每分鐘就緒幾份, 換完全部要幾分鐘)。
    """
    home, ready_at = [i % nodes for i in range(pods)], [0] * pods
    curve, t, busy_until, node, done = [], 0, 0, 0, None
    draining = set()
    while done is None or t < done + warm + 5:
        if node < nodes and t >= busy_until:
            draining = {node}
            left = [p for p in range(pods) if home[p] == node]
            for p in left:
                ok = sum(ready_at[q] <= t for q in range(pods))
                # 還沒就緒的那一份：預設要等整組夠健康才請得走；已就緒的：請走之後不能低於底線
                if limit is None or (ok >= pods - limit if ready_at[p] > t else ok - 1 >= pods - limit):
                    load = Counter(home[q] for q in range(pods))
                    home[p] = min((n for n in range(nodes) if n not in draining), key=lambda n: (load[n], n))
                    ready_at[p] = t + warm
            if not any(home[p] == node for p in range(pods)):
                node, busy_until = node + 1, t + swap
                if node == nodes:
                    done = busy_until
        curve.append(sum(r <= t for r in ready_at))
        t += 1
        assert t < 5000, "換不完：PDB 和份數的組合讓排空永遠不會結束"
    return curve, done


def main():
    print("[一台一台換] 8 個節點、24 份、換一台 4 分鐘")
    print("  " + pad("", 34) + "最少剩幾份　剩不到三分之一　換完要多久")
    for text, warm, limit in (("暖機 25 分鐘，沒有 PDB", 25, None), ("暖機 25 分鐘，PDB 最多少 30%", 25, 8),
                              ("暖機 1 分鐘，沒有 PDB", 1, None), ("暖機 1 分鐘，PDB 最多少 30%", 1, 8)):
        curve, done = wave(warm=warm, limit=limit)
        print(f"  {pad(text, 34)}{min(curve):>6} 份　　{sum(c < 8 for c in curve):>8} 分鐘　　{done:>4} 分鐘")
    curve, _ = wave()
    print("  第一種的就緒份數，每 4 分鐘看一次：" + " ".join(str(c) for c in curve[:61:4]))


if __name__ == "__main__":
    sys.exit(main())
