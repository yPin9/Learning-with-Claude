"""評分器自己有沒有牙齒：弄壞參考解答要被抓到；別種合理的答案不能被擋；再看是誰的功勞。"""
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from ch02.text import pad                                             # noqa: E402
from score import check_form, check_text, judge, simulate            # noqa: E402

BASE = json.loads((HERE / "solution/plan.json").read_text(encoding="utf-8"))
OTHER = json.loads((HERE / "machines/plan.json").read_text(encoding="utf-8"))
rank = lambda pay, order, seatmap, report: {"pay": pay, "order": order, "map": seatmap, "report": report}
RANKED, NEVER = BASE["change"]["shed"], {"edge_tries": 1, "order_tries": 1}

WRONG = [  # (弄壞什麼, change, 應該在哪個情境倒下)
    ("只加機器，加到上限", {"seat_machines": 10}, "變慢"),
    ("只加退避與抖動", {"backoff": 0.5}, "變慢"),
    ("只把逾時對齊（Ch 22 的建議）", {"edge_timeout": 2.5, "edge_tries": 1, "order_tries": 2}, "變慢"),
    ("只有重試預算，隊伍沒有上限", {"retry_budget": 0.1}, "少一區"),
    ("只有分級，重試照舊", {"shed": RANKED}, "少一區"),
    ("重試預算＋隊伍上限，沒有分級", {"retry_budget": 0.1, "seat_queue": 20}, "少一區"),
    ("分級，但新訂單排在付款前面", {"retry_budget": 0.1, "shed": rank(6, 20, 12, 2)}, "少一區"),
    ("不重試＋加機器，隊伍沒有上限", {**NEVER, "seat_machines": 10, "report_off": True}, "人潮三倍"),
    ("候位室只放 60 人", {"door": 60, "retry_budget": 0.1, "shed": RANKED}, "順利"),
    ("新訂單那一級填 0，等於不賣", {"retry_budget": 0.1, "shed": rank(20, 0, 6, 2)}, "順利"),
]
FINE = [  # 都是合理的答案，要通過
    ("完全不重試，而不是給預算", {**NEVER, "shed": RANKED}),
    ("只改兩項：重試預算與分級", {"retry_budget": 0.1, "shed": RANKED}),
    ("分級，但隊伍讓它長兩倍", {"retry_budget": 0.1, "shed": rank(40, 24, 12, 4)}),
    ("不分級，改用機器：另一組解答", OTHER["change"]),
]


def broken_forms():
    def edit(f):
        d = deepcopy(BASE)
        f(d)
        return d
    yield "一次改五項", edit(lambda d: d["change"].update(report_off=True))
    yield "座位服務加到 20 台", edit(lambda d: d.update(change={"retry_budget": 0.1, "shed": RANKED, "seat_machines": 20}))
    yield "填了和現在一樣的值", edit(lambda d: d["change"].update(order_tries=3))
    yield "設定名稱打錯", edit(lambda d: d["change"].update(retry_buget=d["change"].pop("retry_budget")))
    yield "重試預算填 NaN", edit(lambda d: d["change"].update(retry_budget=math.nan))
    yield "分級少了付款那一級", edit(lambda d: d["change"]["shed"].pop("pay"))
    for k in BASE["why"]:
        yield f"{k} 沒寫理由", edit(lambda d, k=k: d["why"].update({k: ""}))
    for k in BASE["sees"]:
        yield f"{k} 沒寫看到什麼", edit(lambda d, k=k: d["sees"].update({k: "系統忙碌"}))
    yield "說沒有擋不住的事", edit(lambda d: d.update(not_covered=["目前沒有發現任何問題"]))
    yield "沒有人簽名", edit(lambda d: d.update(signed_by=""))


if __name__ == "__main__":
    missed = 0
    forms = list(broken_forms())
    quiet = [n for n, d in forms if not (check_form(d) or check_text(d))]
    missed += len(quiet)
    print(f"[格式與說明] 弄壞 {len(forms)} 種，沒抓到 {len(quiet)} 種" + ("：" + "、".join(quiet) if quiet else ""))
    with ProcessPoolExecutor(4) as pool:
        go = lambda change, **kw: simulate(change, pool=pool, **kw)
        print(f"[設定錯誤] {len(WRONG)} 種")
        for name, change, scene in WRONG:
            assert not check_form({"change": change}), name
            _, bad = judge(scene, go(change, scenes=[scene], seeds=[3])[scene])      # 一個種子就倒，三個種子一定也倒
            missed += not bad
            print("  " + pad(name, 32) + (f"[{scene}] {bad[0]}" if bad else "沒抓到"))
        print(f"[其他合理的答案，不能被擋] {len(FINE)} 種")
        for name, change in FINE:
            bad = check_form({"change": change}) + [f"[{c}] {b}" for c, r in go(change).items() for b in judge(c, r)[1]]
            missed += bool(bad)
            print("  " + pad(name, 32) + ("；".join(bad) or "通過"))
        lucky = {"edge_tries": 1, "order_tries": 2, "seat_machines": 10, "report_off": True}
        got = [r["bought"] for r in go(lucky, scenes=["少一區"], seeds=range(1, 9))["少一區"]]
        print("[同一組設定，八個種子] 只試兩次＋加機器，少一個可用區時買到的比例")
        print("  " + "　".join(f"{x:.0%}" for x in got))
        print("[誰的功勞] 買到的比例，種子 3")
        print("  " + pad("", 26) + "變慢  少一區  人潮三倍")
        two = {k: BASE["change"][k] for k in ("retry_budget", "shed")}
        for name, change in {"二月的設定": {}, "只有重試預算": {"retry_budget": 0.1}, "只有分級": {"shed": RANKED},
                             "重試預算＋分級": two, "參考解答的四項": BASE["change"],
                             "四項拿掉分級": {k: v for k, v in BASE["change"].items() if k != "shed"},
                             "四項再加斷路器": {**BASE["change"], "breaker": True}}.items():
            r = go(change, scenes=["變慢", "少一區", "人潮三倍"], seeds=[3])
            print("  " + pad(name, 26) + "".join(f"{r[x][0]['bought']:{w}.0%}" for x, w in (("變慢", 4), ("少一區", 8), ("人潮三倍", 10))))
    print("[評分器看不到的] sees 寫得很好、但畫面根本沒做；signed_by 填了沒看過的人 → PASS")
    sys.exit(1 if missed else 0)
