"""把 408 次部署拆開：哪些是空的、哪些是同一批切開送、真正上線了幾批。"""
import sys
from collections import Counter
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import T2, TEAMS, between, hours, rows
from ellab.stats import median

H1, END, NEAR = D(2026, 1, 1), D(2027, 1, 1), 30  # 相隔 30 分鐘內算同一批


def deploys(team, a, b):
    return sorted((x for x in between(rows("deploys"), "deployed", a, b) if x["team"] == team), key=lambda x: x["deployed"])


def batches(ds):
    """拿掉空的，再把前後相隔 NEAR 分鐘內的併成一批。"""
    out = []
    for x in (d for d in ds if d["changes"] > 0):
        if out and hours(out[-1][-1]["deployed"], x["deployed"]) * 60 <= NEAR:
            out[-1].append(x)
        else:
            out.append([x])
    return out


def weeks(a, b):
    return (b - a).days / 7


if __name__ == "__main__":
    print("[司機隊] 每週幾次        上半年   下半年")
    h1, h2 = deploys("司機隊", H1, T2), deploys("司機隊", T2, END)
    w1, w2 = weeks(H1, T2), weeks(T2, END)
    for name, f in (("報出來的部署次數", len), ("有帶變更的部署", lambda d: sum(x["changes"] > 0 for x in d)), ("真正上線的批次", lambda d: len(batches(d)))):
        print(f"  {name:　<9}{f(h1) / w1:7.1f}  {f(h2) / w2:7.1f}   {f(h2) / w2 / (f(h1) / w1):.1f} 倍")
    size = lambda d: median(sum(x["changes"] for x in b) for b in batches(d))
    print(f"  每一批帶幾個變更（中位數）  {size(h1):.0f}        {size(h2):.0f}")
    print(f"  每週上線的變更          {sum(x['changes'] for x in h1) / w1:.1f}     {sum(x['changes'] for x in h2) / w2:.1f}")
    empty = [x for x in h2 if x["changes"] == 0]
    print(f"[下半年] {len(h2)} 次＝空的 {len(empty)}＋同一批切開多出來的 {len(h2) - len(empty) - len(batches(h2))}＋真正的 {len(batches(h2))}")
    print("  空的部署落在星期", dict(sorted(Counter(x["deployed"].weekday() + 1 for x in empty).items())), f"｜其中失敗 {sum(x['failed'] for x in empty)} 次")
