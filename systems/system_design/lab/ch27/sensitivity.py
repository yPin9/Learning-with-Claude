"""哪個假設會翻盤？一次改一個，再全部一起晃。"""
import random
import sys

sys.path.insert(0, ".")
from ch27.tco import NUM, best, load, total, wan
from sdlab import case
from sdlab.stats import table

SHORT = {"不做": "不做", "欄位設定＋郵遞區號檔": "設定", "地址查核 API": "API", "開源地址解析器": "開源", "自己寫解析器": "自建"}


def change(opts, name, **kw): return [{**o, **{k: f(o[k]) for k, f in kw.items()}} if o["option"] == name else o for o in opts]


def one_by_one(opts):
    api, cfg, own = "地址查核 API", "欄位設定＋郵遞區號檔", "自己寫解析器"
    tries = [("原本的假設", opts, {}), ("量多五成", opts, dict(volume=1.5)), ("客服單其實只有一半", opts, dict(tickets=75)), ("客服單其實有兩倍", opts, dict(tickets=300)),
             ("人日貴五成", opts, dict(day=case.PERSON_DAY * 1.5)), ("API 漲價三成", change(opts, api, ntd_per_1000=lambda x: x * 1.3), {}),
             ("看不懂的是 6%，不是 3%", change(opts, api, called=lambda x: x * 2), {}), ("設定只解決兩成", change(opts, cfg, tickets_left=lambda x: .8), {}),
             ("自建只要一半人日", change(opts, own, setup_days=lambda x: x / 2, ops_days_per_year=lambda x: x / 2), {})]
    rows = []
    for name, o, kw in tries:
        t = sorted(o, key=lambda x: total(x, **kw)); rows.append((name, *(wan(total(x, **kw)) for x in o), f"{SHORT[t[0]['option']]}（贏 {(total(t[1], **kw) - total(t[0], **kw)) / 1e4:.0f} 萬）"))
    print("[一次改一個假設，三年總成本 萬元]"); table(rows, ["改了什麼", *SHORT.values(), "最便宜"], right=range(1, 6))


def together(opts, n=10_000, seed=case.SEED):
    """每個輸入各自乘上 0.5～2 倍（對數均勻），看誰最便宜，以及選它最多會後悔多少。"""
    rng = random.Random(seed); wins = dict.fromkeys(SHORT, 0); regret = {k: [] for k in SHORT}; f = lambda: 2 ** rng.uniform(-1, 1)
    for _ in range(n):
        world = [{**o, **{k: min(1.0, o[k] * f()) if k in ("tickets_left", "called") and o[k] < 1 else o[k] if k in ("tickets_left", "called") else o[k] * f() for k in NUM}} for o in opts]
        kw = dict(volume=f(), tickets=150 * f()); costs_ = {o["option"]: total(o, **kw) for o in world}; low = min(costs_.values())
        wins[min(costs_, key=costs_.get)] += 1
        for k, v in costs_.items(): regret[k].append(v - low)
    print("[全部一起晃，每個假設 0.5～2 倍，一萬次]")
    table([(SHORT[k], f"{wins[k] / n:.0%}", wan(sum(regret[k]) / n), wan(sorted(regret[k])[int(n * .95)])) for k in SHORT], ["選項", "最便宜的比例", "平均多付 萬", "倒楣時多付 萬"], right=(1, 2, 3))


if __name__ == "__main__": o = load(); one_by_one(o); together(o)
