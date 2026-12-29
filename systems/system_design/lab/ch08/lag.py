"""手機說「已送達」，點進去還寫「配送中」：如果把查詢頁移到唯讀副本，會多常發生？四種做法比一比。
簡化：副本落後與點開時間都是假設的分布；沒有算瀏覽器快取。每個情境模擬 20 萬則通知。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.stats import table

N = 200_000
CLICK_MEDIAN, CLICK_SIGMA = 60, 1.5                    # 收到通知到點開，中位數 60 秒，最快的人兩三秒
# 副本落後（秒）：(平常的中位數, 正在跑大報表的時間比例, 那時最多落後幾秒)
SCENES = {"副本正常": (.2, 0, 0), "副本常常在跑報表": (.2, .10, 90)}
DELAY = 30                                             # 「晚點再通知」的秒數


def lag(rng, scene):
    usual, busy, worst = scene
    return rng.uniform(0, worst) if rng.random() < busy else rng.lognormvariate(0, .8) * usual


def run(scene, seed=case.SEED):
    """回傳 {做法: (點開看到舊狀態的比例, 看到新狀態後重新整理又變舊的比例, 讀主庫的比例, 通知晚幾秒)}。"""
    rng = random.Random(seed); old = dict.fromkeys(("副本", "延後", "版本"), 0); back = {"只有第一次帶版本": 0}
    for _ in range(N):
        click = CLICK_MEDIAN * rng.lognormvariate(0, CLICK_SIGMA); d = lag(rng, scene)
        behind = click < d                             # 點開時，這筆更新還沒到副本
        old["副本"] += behind; old["延後"] += click + DELAY < d
        if behind: back["只有第一次帶版本"] += click + rng.uniform(3, 20) < d      # 重新整理時忘了帶版本，回去讀副本
    p = lambda x: x / N
    return {"直接讀副本": (p(old["副本"]), 0, 0, 0), "一律讀主庫": (0, 0, 1, 0), f"通知晚 {DELAY} 秒送": (p(old["延後"]), 0, 0, DELAY),
            "連結帶版本，副本太舊才讀主庫": (0, 0, p(old["副本"]), 0), "同上，但重新整理時沒帶版本": (0, p(back["只有第一次帶版本"]), p(old["副本"]), 0)}


def main():
    delivered = case.PARCELS_PER_MONTH / case.DAYS * case.PEAK_DAY
    for name, scene in SCENES.items():
        r = run(scene); print(f"[{name}] 檔期最高日 {delivered:,.0f} 則「已送達」，假設每則都有人點開")
        table([(k, f"{a:.2%}", f"{a * delivered:,.0f}", f"{b:.2%}", f"{m:.1%}", w) for k, (a, b, m, w) in r.items()],
              ["做法", "點開是舊的", "一天幾人", "重新整理後倒退", "讀主庫", "通知晚幾秒"], right=(1, 2, 3, 4, 5))
    x = [run(SCENES["副本常常在跑報表"], seed=k)["直接讀副本"][0] for k in range(1, 6)]
    print(f"換五個種子，「直接讀副本」在 {min(x):.2%} 到 {max(x):.2%}")


if __name__ == "__main__": main()
