"""插單的三種接法：誰有空誰接、隨機落在每個人頭上、每週一人輪值全部擋下。

沿用 team_queue 的規則（每人每天 1 人日、手上每多一件損失固定比例、插單先做），多了兩件事：
插單可以指定給輪值的人；插單打斷計畫工作的那天，另外損失 resume 天去接回原來的思路。
"""
import numpy as np

PEOPLE, WEEKS = 5, 52


def sim(mode, per_week=2.2, work=4.0, inter=1.5, arrivals=4.0, limit=2, switch=.05, resume=.3, seed=0):
    r = np.random.default_rng(seed)
    arr = r.poisson(arrivals / 5, WEEKS * 5); hot = r.poisson(per_week / 5, WEEKS * 5)
    sizes, hots, who = iter(r.exponential(work, 9999)), iter(r.exponential(inter, 9999)), iter(r.integers(0, PEOPLE, 9999))
    queue, hands, plan, urgent, hit = [], [[] for _ in range(PEOPLE)], [], [], set()
    for day in range(WEEKS * 5):
        duty, lost = day // 5 % PEOPLE, [0.0] * PEOPLE
        queue += [[day, next(sizes), 0] for _ in range(arr[day])]
        for _ in range(hot[day]):
            w = {"隨機": next(who), "輪值": duty}.get(mode, min(range(PEOPLE), key=lambda i: len(hands[i])))
            if any(not j[2] for j in hands[w]):
                lost[w] += resume
            hit.add((day // 5, w))
            hands[w].append([day, next(hots), 1])
        for i in sorted(range(PEOPLE), key=lambda i: len(hands[i])):
            cap = limit - (mode == "輪值" and i == duty)          # 輪值那週少拿一件計畫工作
            while queue and sum(not j[2] for j in hands[i]) < cap:
                hands[i].append(queue.pop(0))
        for i, mine in enumerate(hands):
            if not mine:
                continue
            power = max(.2, 1 - switch * (len(mine) - 1) - lost[i])
            doing = [j for j in mine if j[2]] or mine
            for j in doing:
                j[1] -= power / len(doing)
            for j in [j for j in mine if j[1] <= 1e-9]:
                mine.remove(j); (urgent if j[2] else plan).append(day - j[0] + 1)
    return len(plan), float(np.mean(plan)), float(np.mean(urgent)), PEOPLE - len(hit) / WEEKS


if __name__ == "__main__":
    for resume in (0, .5):
        print(f"[被打斷一次，當天另外損失 {resume} 天]  一年做完的計畫工作｜到達到完成｜插單多久處理完｜每週有幾人完全沒被碰到")
        for mode in ("隨機", "誰有空誰接", "輪值"):
            a = np.mean([sim(mode, resume=resume, seed=s) for s in range(60)], axis=0)
            print(f"  {mode:<6} {a[0]:4.0f} 件｜{a[1]:5.1f} 天｜{a[2]:4.1f} 天｜{a[3]:.1f} 人")
