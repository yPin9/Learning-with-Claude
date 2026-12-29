"""換掉作業題之後會怎樣？30 人的漏斗模擬。所有參數都是假設，只用來找「哪個假設會翻盤」。"""
import numpy as np

N, EMPLOYED, RUNS = 30, 23, 20000
QUIT = 14 / 23         # 渡口在職者沒交作業的比例
LIVE = 70 / 60 * 2     # 90 分鐘版：兩位面試官各在場 50 分鐘、評分 20 分鐘
ACCEPT = .5            # 每張錄取通知被接受的機率
EX, IV = .5, .6        # 實作分數、面談分數和真實能力的相關
SEATS = 8              # 實作之後請幾位面談


def noisy(r, ability, corr):
    return corr * ability + np.sqrt(1 - corr**2) * r.standard_normal(ability.shape)


def run(drop, seats=SEATS, hours_ex=1.0, exercise=True, tilt=0.0, ex=EX, seed=19):
    """drop：在職者在這一關離開的比例；tilt：能力每高一個標準差，離開的機率多幾個百分點。"""
    r = np.random.default_rng(seed)
    a = r.standard_normal((RUNS, N))
    emp = np.arange(N) < EMPLOYED
    stay = ~(emp & (r.random((RUNS, N)) < np.clip(drop + tilt * a, 0, 1)))
    s1 = np.where(stay, noisy(r, a, ex) if exercise else r.standard_normal(a.shape), -np.inf)
    order1 = np.argsort(-s1, axis=1)
    n_stay = stay.sum(1)
    seat = np.zeros_like(stay)
    np.put_along_axis(seat, order1[:, :seats], True, axis=1)
    seat &= stay
    s2 = np.where(seat, noisy(r, a, IV) + (.5 * np.where(stay, s1, 0) if exercise else 0), -np.inf)
    order2 = np.argsort(-s2, axis=1)[:, :3]                 # 最多發三張通知，照順序
    ok = np.take_along_axis(seat, order2, 1) & (r.random((RUNS, 3)) < ACCEPT)
    hired = ok.any(1)
    who = np.take_along_axis(order2, ok.argmax(1)[:, None], 1)[:, 0]
    rank = (a > a[np.arange(RUNS), who][:, None]).sum(1) + 1  # 在 30 人裡排第幾
    top5 = (np.argsort(np.argsort(-a, 1), 1) < 5)
    hrs = (n_stay * hours_ex if exercise else 0) + seat.sum(1) * 8
    return dict(left=n_stay.mean(), top=(top5 & stay).sum(1).mean(), hire=hired.mean(), rank=rank[hired].mean(), strong=(hired & (rank <= 5)).mean(), hours=np.mean(hrs))


def line(name, x):
    print(f"  {name}｜{x['left']:4.0f} 人｜{x['top']:.1f} 位｜{x['strong']:.0%}｜{x['hours']:3.0f} 小時")


if __name__ == "__main__":
    print("[三種做法] 30 人收到邀請，23 人在職；留下的人｜前五強還剩｜錄到前五強｜面試官工時")
    line("帶回家 6 小時（在職者走 61%）       ", run(QUIT))
    line("90 分鐘實作討論（在職者走 20%）     ", run(.2, hours_ex=LIVE))
    line("沒有這一關，抽 8 位直接面談         ", run(0, exercise=False))
    line("沒有這一關，30 位全部面談           ", run(0, exercise=False, seats=30))
    print("[90 分鐘版的離開比例要多高才會輸給作業題] 錄到前五強的機率")
    base = run(QUIT)["strong"]
    print(f"  作業題 {base:.0%}｜" + "｜".join(f"走 {d:.0%}：{run(d, hours_ex=LIVE)['strong']:.0%}" for d in (.05, .2, .4, .6, .7)))
    print("[如果 90 分鐘版比較不準] 在職者走 20%，實作和能力的相關")
    print("  " + "｜".join(f"{c}：{run(.2, hours_ex=LIVE, ex=c)['strong']:.0%}" for c in (.5, .4, .3, .2, .1, 0)))
    print("[如果越強的在職者越會離開作業題] 能力每高 1 個標準差，多走幾個百分點")
    print("  " + "｜".join(f"+{int(t * 100)}：前五強剩 {(x := run(QUIT, tilt=t))['top']:.1f} 位、錄到 {x['strong']:.0%}" for t in (0, .1, .2)))
