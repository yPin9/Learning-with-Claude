"""45 分鐘的提示卡。實際練習：uv run python ch39/clock.py；只看卡片：加 --fast；換長度：--minutes 60"""
import argparse
import sys
import time

sys.path.insert(0, ".")
from sdlab.stats import table

# 名稱、分鐘、這一段結束時要留下的東西、時間到了還沒好怎麼辦
CARDS = [("釐清", 5, "一句話的範圍、兩三個假設、最不能出錯的是什麼", "把剩下的問題變成假設，說出口，往前走"),
         ("量級", 4, "尖峰每秒幾次、存多少，以及它排除了什麼", "只留尖峰那一個數字"),
         ("最小設計", 8, "一筆資料從頭走到尾，圖上每個方塊都用得到", "拿掉方塊，先走完一條路"),
         ("加壓", 18, "兩到三輪：哪裡先壞、改什麼、付出什麼", "問面試官想看哪一塊，只做那一塊"),
         ("失敗與演進", 6, "兩個會壞的地方、使用者看到什麼、十倍時先換什麼", "至少說一個，說清楚使用者看到什麼"),
         ("收尾", 4, "三句總結、一個最沒把握的地方、你的問題", "只說最沒把握的地方")]


def plan(minutes=45):
    """照比例換算成別的長度，回傳 [(名稱, 開始, 結束, 產出, 沒做完時)]，單位是分鐘。"""
    if minutes < 20: raise ValueError("少於 20 分鐘走不完六段，先和對方講好要跳過哪幾段")
    total, at, out = sum(c[1] for c in CARDS), 0.0, []
    for name, m, made, late in CARDS: out.append((name, at, at + m / total * minutes, made, late)); at = out[-1][2]
    return out


def mark(m): return f"{int(m):02d}:{round(m % 1 * 60):02d}"


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--fast", action="store_true"); a.add_argument("--minutes", type=int, default=45); a = a.parse_args()
    cards = plan(a.minutes)
    if a.fast: table([(f"{mark(s)}–{mark(e)}", n, m) for n, s, e, m, _ in cards], ["時間", "段落", "這一段結束時要留下"]); sys.exit()
    began = time.monotonic()
    for n, s, e, made, late in cards:
        print(f"\n[{mark(s)}] {n}（到 {mark(e)}）\n  留下：{made}", flush=True)
        for at, text in ((e - 1, f"  剩一分鐘。還沒好的話：{late}"), (e, None)):
            time.sleep(max(0, began + at * 60 - time.monotonic()))
            if text: print("\a" + text, flush=True)
    print("\n時間到。先寫下你最想重來的那一分鐘，再看逐字稿。")
