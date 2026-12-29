"""六個人的排名都不變，換一種表決方法，贏的路就不同。排名是照 Ch 1 各人的立場填的，假設。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib.fmt import table

RANK = {"子晴（行銷）": "單店 AI 診所 連鎖 省錢 日本", "柏彥（業務）": "連鎖 日本 AI 診所 單店 省錢", "曉蓉（客戶成功）": "診所 單店 連鎖 AI 省錢 日本",
        "家瑋（工程）": "省錢 單店 診所 連鎖 AI 日本", "佩珊（財務）": "省錢 連鎖 診所 單店 AI 日本", "若寧（執行長）": "日本 連鎖 AI 診所 省錢 單店"}
R = {k: v.split() for k, v in RANK.items()}; OPT = sorted({o for v in R.values() for o in v})
if any(sorted(v) != OPT for v in R.values()): raise SystemExit("有人的排名漏了選項或重複")


def top(score): m = max(score.values()); return "、".join(sorted(o for o in score if score[o] == m)) + f"（{m}）"
def first(alive): return {o: sum(next(x for x in v if x in alive) == o for v in R.values()) for o in alive}


if __name__ == "__main__":
    print("[六個人的排名，左邊最想要]"); table([[k, *v] for k, v in R.items()], ["", *[f"第 {i}" for i in range(1, 7)]])
    points = {o: sum(5 - v.index(o) for v in R.values()) for o in OPT}; last = {o: sum(v[-1] == o for v in R.values()) for o in OPT}; ok = {o: sum(v.index(o) < 3 for v in R.values()) for o in OPT}
    print("[同一張表，不同的算法]"); table([["每人一票，最多票贏", top(first(OPT))], ["排名換成分數，5 到 0", top(points)], ["前三名都算同意，最多人同意", top(ok)], ["每人否決一條（自己的最後一名），剩下的", "、".join(o for o in OPT if last[o] == 0)]], ["", "贏的"])
    print("[兩兩對決] " + "；".join(f"{a} 對 {b} {sum(v.index(a) < v.index(b) for v in R.values())}：{sum(v.index(a) > v.index(b) for v in R.values())}" for a, b in (("連鎖", "單店"), ("連鎖", "診所"), ("連鎖", "省錢"), ("單店", "診所"), ("省錢", "單店"))))
