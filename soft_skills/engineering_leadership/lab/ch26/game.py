"""同一個隊、同樣的力氣，換三種季目標，會怎麼反應。全部是假設；重點在方向，不在數字。"""
import numpy as np

WEEKS, POWER, RUNS = 26, 22, 400  # 26 週、每週 22 人日
r = np.random.default_rng(26)


def season(goal=None):
    """回傳：每週部署、每週完成件數、報出來的失敗率、客戶真的遇到的失敗（次／半年）、交出去的價值。"""
    out = []
    for _ in range(RUNS):
        size = np.clip(r.lognormal(np.log(3.5), .6, 600), .5, 20)         # 待辦清單：每件幾人日
        value = size * r.lognormal(0, .5, 600)                            # 價值大致跟大小成比例
        power, ship = POWER * WEEKS, 4.0 * WEEKS                          # 本來每週上線 4 批
        shown = ship
        order = np.argsort(-(value / size))                               # 正常：先做最划算的
        if goal == "部署":
            shown, power = 15 * WEEKS, power - 11 * WEEKS * .05           # 多湊一次花 0.05 人日
        if goal == "件數":
            order = np.argsort(size)                                      # 先做最小的
        done = order[np.cumsum(size[order]) <= power]
        broke = r.binomial(int(ship), .10)
        said = r.binomial(broke, .3) if goal == "失敗率" else broke       # 七成改叫「設定調整」
        out.append((shown / WEEKS, len(done) / WEEKS, said / shown, broke, value[done].sum()))
    return np.mean(out, 0)


base = season()
print("季目標        每週部署  每週完成  報出來的失敗率  客戶遇到的失敗  交出去的價值")
for name, goal in (("沒有目標", None), ("部署次數", "部署"), ("完成件數", "件數"), ("失敗率", "失敗率")):
    d, n, f, b, v = season(goal)
    print(f"  {name}     {d:5.1f}    {n:5.1f}      {f:5.1%}        {b:4.1f} 次       {v / base[4]:4.0%}")
