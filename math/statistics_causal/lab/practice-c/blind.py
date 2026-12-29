"""參考解答抓不到的四種壞報告。每一種的資料表都很乾淨，錯在表外面。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "solution"))
from analyzer import analyze  # noqa: E402
from factory import KINDS, draw, exam_plan, np, pd, txt  # noqa: E402

N, REPS = 12_000, 100


def steal(g):
    """新版的人搶走外送員，舊版的人因此少點。兩組差 0.12，全部換成新版時大家都一樣，等於 0。"""
    a, b = (draw(g, N, effect=e)[0] for e in (-0.06, 0.06))
    return pd.concat([a[a.arm == 1].assign(arm=0), b[b.arm == 1].assign(user=lambda d: d.user + N)], ignore_index=True)


def swapped(g):
    df = draw(g, N, effect=-0.12)[0]
    return df.assign(arm=1 - df.arm)


def double(g):
    """新版的畫面有下單的人裡，一成七會多送一次「完成」，後台多記一單。沒有人真的多點。"""
    df = draw(g, N)[0]
    return df.assign(orders=df.orders + ((df.arm == 1) & (df.orders > 0) & (g.random(len(df)) < 0.17)).astype(int))


WORLDS = [("（對照）乾淨，而且值得", "+0.12", lambda g: KINDS["乾淨，而且值得"](g)[0]), ("兩組搶同一批外送員", "0", steal), ("組別標籤貼反", "-0.12", swapped),
          ("新版多記了一筆完成", "0", double), ("兩組少一樣多人，種類不同", "0", lambda g: draw(g, N, both=0.45)[0])]
rows, rate = [], []
for i, (name, true, make) in enumerate(WORLDS):
    g = np.random.default_rng([51, i])
    r = [(d := make(g), analyze(d, exam_plan())) for _ in range(REPS)]
    est = [o["est"] for _, o in r if o["est"] is not None]
    rate.append(np.mean([o["verdict"] == "可簽" for _, o in r]))
    rows.append([name, true, f"{np.mean(est):+.2f}", f"{rate[-1]:.0%}"])
print(f"[參考解答，每種 {REPS} 份]")
print(txt.table(rows, ["壞在哪裡", "全部上線的真正效果", "表上量到", "放行"]))
sys.exit(0 if min(rate[1:4]) > 0.5 else 1)  # 哪天真的抓得到了，教材要改
