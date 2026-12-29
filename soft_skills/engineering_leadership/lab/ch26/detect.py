"""找出「數字變好、事情沒變」的部署紀錄，再示範它抓不到什麼、又會冤枉誰。"""
from datetime import timedelta

from unpack import D, END, H1, T2, TEAMS, batches, deploys


def flags(ds):
    """兩條規則。每條都是「請去問一句」，不是判決。"""
    if not ds:
        raise ValueError("沒有任何部署，不能說沒有問題")
    empty = sum(d["changes"] == 0 for d in ds) / len(ds)
    real = [d for d in ds if d["changes"] > 0]
    split = 1 - len(batches(ds)) / len(real) if real else 0
    out = []
    if empty > .10:
        out.append(f"空的部署 {empty:.0%}")
    if split > .25:
        out.append(f"同一批切開送 {split:.0%}")
    return out


def show(name, ds):
    f = flags(ds)
    print(f"  {'✗' if f else '✓'} {name}　{len(ds)} 次" + (f"：{'、'.join(f)}" if f else ""))


def fake(day_changes, gap_min, pad):
    """造一串部署：每天的變更逐個送，相隔 gap_min 分鐘；pad＝另外補幾次「只改一行註解」。"""
    out = []
    for i, n in enumerate(day_changes):
        t = D(2026, 7, 1, 9) + timedelta(days=i)
        out += [dict(deployed=t + timedelta(minutes=gap_min * k), changes=1) for k in range(n + pad)]
    return out


if __name__ == "__main__":
    print("[渡口的資料] 2026 下半年")
    for t in TEAMS:
        show(t, deploys(t, T2, END))
    show("司機隊（上半年）", deploys("司機隊", H1, T2))
    print("[換個方法湊]")
    show("每次補一行註解、隔三小時送", fake([1, 2, 1, 2, 1] * 20, 180, 2))
    print("[沒有人在湊]")
    show("全自動，每個變更合併就上線", fake([4, 3, 5, 4, 3] * 20, 20, 0))
