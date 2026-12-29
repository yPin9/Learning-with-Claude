"""檢查器與參考解答都看不到的事：世界和工廠假設的不同時，報表照樣很有自信。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "solution"))
from factory import ACTIONS, LINE, MISS, est, mine, np, shops, subscriptions, truth, world  # noqa: E402
from reports import churn_report, warn  # noqa: E402

REPS, CALL, g = 60, ACTIONS["客服主管打電話"], np.random.default_rng(67)
logit = lambda p: np.log(p / (1 - p))  # noqa: E731

T, out = truth("cliff"), []
for s in range(REPS):
    df = subscriptions("cliff", 8_000 + s)[0]
    lost = (df.cancelled == 1) & (g.random(len(df)) < 0.30)     # 想退的人懶得按，讓信用卡過期；系統只記「停止扣款」
    r = churn_report(df.assign(cancelled=df.cancelled.where(~lost, 0)))["still12"]
    out.append([r[0][0], r[1][0], r[0][1] <= T[0][0] <= r[0][2]])
a, b, hit = np.mean(out, 0)
print("[一] 三成退訂的人沒有按退訂，只是讓信用卡過期，紀錄當成「還在訂，後來看不到」")
print(f"  一年後還在訂：自己來的報 {a:.0%}（真 {T[0][0]:.0%}），首月 1 元報 {b:.0%}（真 {T[1][0]:.0%}）；自稱 95% 的區間，套中 {hit:.0%}")

out = []
for s in range(REPS):
    df, p = shops(8_000 + s)
    now = world.expit(logit(p) + g.normal(0, 0.5, len(p)))      # 這個月剛好下雨、剛好缺人
    r = warn(df.assign(late=g.binomial(df.orders, now)), CALL, MISS)
    on = np.isin(df.shop, r["shops"])
    out.append([on.sum(), r["wrong"], (on & (p <= LINE)).sum()])
n, say, real = np.mean(out, 0)
print("[二] 每家店每個月另有運氣（天氣、缺人），一整個月一起好或一起壞")
print(f"  電話名單 {n:.0f} 家，說會錯怪 {say:.0f} 家；平常其實沒有超標的有 {real:.0f} 家")

out = []
for s in range(REPS):
    reg, own, area = g.normal(0, 0.35, world.REGIONS), g.normal(0, 0.45, 800), g.integers(0, world.REGIONS, 800)
    df = shops(8_000 + s)[0]
    df = df.assign(late=g.binomial(df.orders, world.expit(-2 + reg[area] + own)))
    on = np.isin(df.shop, warn(df, CALL, MISS)["shops"])
    out.append([on.sum(), (on & (world.expit(-2 + own) <= LINE)).sum()])
n, real = np.mean(out, 0)
print("[三] 遲到率有一部分來自地區（塞車、電梯大樓多），不是店家能控制的")
print(f"  電話名單 {n:.0f} 家，其中 {real:.0f} 家搬到普通的地區就不會超標")

df = mine()[1]
print("[四] 「漏掉一家 NT$2,000」是估的。估錯的話，電話名單會變成")
print("  " + "｜".join(f"NT${m:,} → {len(warn(df, CALL, m)['shops'])} 家" for m in (500, 1_000, 2_000, 4_000, 8_000)))
