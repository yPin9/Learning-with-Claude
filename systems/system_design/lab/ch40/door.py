"""門口：放人的速度，以及誰先進去。人數、搶票程式的數量與速度全是假設。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab.case import SEED
from sdlab.stats import table

PEOPLE, SEATS, EACH = 200_000, 10_000, 2
BOTS, LINKS = 2_000, 10                        # 搶票程式的帳號數，每個帳號開幾條連線


def winners(rule, seed=SEED):
    """前 SEATS/EACH 個帳號拿到票，回傳其中搶票程式的比例。"""
    rng = random.Random(seed); line = []
    for p in range(PEOPLE): line.append((rng.lognormvariate(1.0, .8), ("人", p)))           # 開賣後幾秒按下去，中位數 2.7 秒
    for b in range(BOTS):
        for _ in range(LINKS): line.append((rng.uniform(.02, .2), ("程式", b)))
    if rule == "先到先進": line.sort()
    elif rule == "開賣前到的一起抽，照連線": rng.shuffle(line)
    elif rule == "開賣前到的一起抽，一個帳號一張籤": line = list({w: (t, w) for t, w in line}.values()); rng.shuffle(line)
    got = []; seen = set()
    for _, who in line:
        if who in seen: continue
        seen.add(who); got.append(who)
        if len(got) == SEATS // EACH: break
    return sum(k == "程式" for k, _ in got) / len(got)


if __name__ == "__main__":
    orders = SEATS / EACH; print(f"[門口] {PEOPLE:,} 人搶 {SEATS:,} 張，一人 {EACH} 張：{orders:,.0f} 人買得到，{1 - orders / PEOPLE:.1%} 的人注定空手")
    print(f"  每個人每 5 秒重新整理一次：每秒 {PEOPLE / 5:,.0f} 次；全部訂單平均分在 20 分鐘：每秒 {orders / 1200:.1f} 張訂單")
    table([(f"{m} 分鐘", f"{orders / .7 / (m * 60):.0f}", f"{orders / .7 / (m * 60) * 240:,.0f}") for m in (5, 20, 60)], ["想在幾分鐘內賣完", "每秒放幾人（三成不買）", "同時在裡面的人（每人待 4 分鐘）"], right=(1, 2))
    print("[誰拿到票] 搶票程式占參加帳號的 1%"); table([(r, f"{winners(r):.0%}") for r in ("先到先進", "開賣前到的一起抽，照連線", "開賣前到的一起抽，一個帳號一張籤")], ["放人的規則", "票落到搶票程式手上"], right=(1,))
