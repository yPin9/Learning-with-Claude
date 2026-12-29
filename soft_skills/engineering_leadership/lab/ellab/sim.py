"""團隊模擬：一群人處理一串工作，看利用率、在製品上限與插單如何影響等待。"""
import numpy as np


def team_queue(people=6, arrivals_per_week=5.0, work_days=4.0, interrupts_per_week=0.0, interrupt_days=1.0, wip_limit=None, switch_cost=0.0, weeks=400, seed=1):
    """每人每天 1 人日。wip_limit＝每人同時最多幾件，None＝工作一來就派下去。
    switch_cost＝手上每多一件，當天損失的比例。插單會先做，不受上限約束。
    回傳利用率、cycle（開始到完成）與 lead（到達到完成），單位是工作日。模型省略技能差異與相依。"""
    r = np.random.default_rng(seed)
    queue, hands, done = [], [[] for _ in range(people)], []
    busy = wip_sum = 0
    days = weeks * 5
    plan = lambda h: sum(j[3] == 0 for j in h)
    for day in range(days):
        for _ in range(r.poisson(arrivals_per_week / 5)):
            queue.append([day, None, float(r.exponential(work_days)), 0])
        for _ in range(r.poisson(interrupts_per_week / 5)):
            hands[int(r.integers(people))].append([day, day, float(r.exponential(interrupt_days)), 1])
        while queue:
            mine = min(hands, key=len)
            if wip_limit is not None and plan(mine) >= wip_limit:
                mine = min(hands, key=plan)
                if plan(mine) >= wip_limit:
                    break
            job = queue.pop(0); job[1] = day; mine.append(job)
        wip_sum += sum(map(len, hands))
        for mine in hands:
            if not mine:
                continue
            busy += 1
            cap = max(.2, 1 - switch_cost * (len(mine) - 1))
            doing = [j for j in mine if j[3]] or mine
            for j in doing:
                j[2] -= cap / len(doing)
            for j in [j for j in mine if j[2] <= 1e-9]:
                mine.remove(j)
                if not j[3]:
                    done.append((j[0], j[1], day))
    if not done:
        raise ValueError("模擬期間沒有完成任何工作")
    d = np.array(done[len(done) // 5:])  # 丟掉暖機期
    return dict(utilization=busy / (people * days), avg_wip=wip_sum / days, cycle=float(np.mean(d[:, 2] - d[:, 1]) + 1), lead=float(np.mean(d[:, 2] - d[:, 0]) + 1),
                lead_p85=float(np.percentile(d[:, 2] - d[:, 0], 85) + 1), done=len(done), queued=len(queue))


def finish_days(throughput, items, n=5000, seed=3):
    """蒙地卡羅預測：從過去每週完成數重抽，要幾週才做得完 items 件。回傳每次模擬的週數。"""
    throughput = [int(x) for x in throughput]
    if not throughput or max(throughput) <= 0:
        raise ValueError("需要至少一週有完成的紀錄")
    r = np.random.default_rng(seed)
    out = np.zeros(n, int)
    for i in range(n):
        left = items
        while left > 0:
            left -= int(r.choice(throughput)); out[i] += 1
    return out
