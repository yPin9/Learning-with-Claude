"""練習 D 的評分器。用法：uv run python practice-d/score.py <資料夾>

資料夾裡要有 plan.json。通過回 0，有問題回 1，讀不到檔案回 2。
"""
import gc
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import model                                                        # noqa: E402
from ch22.budget import check as layers                             # noqa: E402

load = lambda name: json.loads((HERE / name).read_text(encoding="utf-8"))
NOW, GOAL = load("now.json"), load("goal.json")
CLASSES = {"pay": "填資料與付款", "order": "選座位", "map": "看座位圖", "report": "主辦報表"}
RANGE = {"edge_timeout": (0.1, 60), "order_timeout": (0.1, 60), "edge_tries": (1, 10), "order_tries": (1, 10),
         "backoff": (0, 60), "retry_budget": (0.01, 1), "seat_queue": (0, 1e6), "door": (1, 1e6), "seat_machines": (1, 1e6)}
WHOLE = {"edge_tries", "order_tries", "seat_queue", "door", "seat_machines"}
FLAG = {"breaker", "drop_expired", "report_off"}
VAGUE = {"", "todo", "待定", "?", "？", "失敗", "錯誤", "稍後再試", "系統忙碌"}
SAY = {"bought": "來的人有多少買到", "finish": "選到座位的人有多少買到", "map": "座位圖打得開"}

number = lambda v, lo, hi: isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi
empty = lambda v: not isinstance(v, str) or v.strip().lower() in VAGUE


def check_form(plan):
    """格式與限制。有問題就不必跑模型。"""
    bad, change = [], plan.get("change")
    if not isinstance(change, dict) or not change:
        return ["change 是空的：一項都沒有改，就是二月那一天"]
    for k, v in change.items():
        if k not in NOW:
            bad.append(f"沒有「{k}」這個設定；可以改的寫在 now.json")
        elif v == NOW[k]:
            bad.append(f"{k}：和現在一樣，不算改")
        elif k in FLAG and not isinstance(v, bool):
            bad.append(f"{k} 要填 true 或 false")
        elif k == "shed" and (not isinstance(v, dict) or set(v) != set(CLASSES) or not all(number(x, 0, 1e6) for x in v.values())):
            bad.append("shed 要有 pay、order、map、report 四個數字：隊伍裡已經有幾筆時，這一級就不再收")
        elif k in RANGE and not (v is None and NOW[k] is None) and not number(v, *RANGE[k]):
            bad.append(f"{k} 要在 {RANGE[k][0]:g} 到 {RANGE[k][1]:g} 之間")
        elif k in WHOLE and v != int(v):
            bad.append(f"{k} 要是整數")
    if len(change) > GOAL["max_changes"]:
        bad.append(f"改了 {len(change)} 項，上限 {GOAL['max_changes']}：每一項都要在開賣前單獨驗證過，也要退得回來")
    if number(m := change.get("seat_machines", 0), 0, 1e6) and m > GOAL["max_machines"]:
        bad.append(f"座位服務 {m:g} 台，上限 {GOAL['max_machines']}：更多的台數從來沒有跑過")
    return bad


def check_text(plan):
    bad, why, sees = [], plan.get("why") or {}, plan.get("sees") or {}
    bad += [f"why 沒有說明 {k} 在擋什麼" for k in plan["change"] if empty(why.get(k)) or len(why[k]) < 8]
    bad += [f"sees 沒有寫「{name}」被放棄時，畫面上看到什麼" for k, name in CLASSES.items() if empty(sees.get(k)) or len(sees[k]) < 8]
    left = plan.get("not_covered")
    if not isinstance(left, list) or len([x for x in left if not empty(x) and len(x) >= 10]) < 2:
        bad.append("not_covered 至少要寫兩件這組設定仍然擋不住的事")
    if empty(plan.get("signed_by")):
        bad.append("signed_by 是空的：要放棄誰，得有人同意")
    return bad


def one(job):
    s, scene, seed = job
    gc.disable()                                                    # 模擬產生大量短命的小物件，跑完再一次回收，快一倍
    out = model.run(s, scene, seed)
    gc.collect()
    return out


def judge(scene, runs):
    """同一個情境的好幾個種子，每一項都拿最差的那一次來比。"""
    bad, worst = [], {k: min(r[k] for r in runs) for k in SAY}
    for k, need in GOAL["scenes"][scene].items():
        if k == "back":
            late = [r["back"] for r in runs]
            if None in late:
                bad.append(f"故障結束後沒有恢復（{late.count(None)}／{len(late)} 次）")
            elif max(late) > need:
                bad.append(f"故障結束後 {max(late):g} 分鐘才恢復，上限 {need:g} 分")
        elif worst[k] < need:
            bad.append(f"{SAY[k]} {worst[k]:.0%}，至少要 {need:.0%}")
    return worst, bad


def simulate(change, scenes=None, seeds=None, pool=None):
    """回傳 {情境: [每個種子的結果]}。"""
    s = {**NOW, **change}
    jobs = [(s, c, x) for c in scenes or GOAL["scenes"] for x in seeds or GOAL["seeds"]]
    if pool is None:
        with ProcessPoolExecutor(3) as ex:
            return simulate(change, scenes, seeds, ex)
    out = {}
    for (_, c, _), r in zip(jobs, pool.map(one, jobs)):
        out.setdefault(c, []).append(r)
    return out


def reminders(change):
    """不扣分的提醒：模型量不到，但上線前要有人回答。"""
    s, notes = {**NOW, **change}, []
    total, bad = layers({"patience": 8, "layers": [
        {"name": "入口", "own": 0, "timeout": s["edge_timeout"], "tries": s["edge_tries"]},
        {"name": "訂單服務", "own": 0.1, "timeout": s["order_timeout"], "tries": s["order_tries"]}, {"name": "座位服務", "own": 0.5}]})
    notes += [f"逾時：{b}" for b in bad] or [f"逾時：最久 {total:g} 秒給使用者答案，內外沒有顛倒"]
    if s["seat_machines"] > NOW["seat_machines"]:
        notes.append("加了機器：資料庫連線夠嗎？新的台數在平靜的早上跑過了嗎（Ch 27）")
    if s["breaker"]:
        notes.append("斷路器：我方主動拒絕的，有沒有被它算成故障？")
    return notes


def score(folder, pool=None):
    plan = json.loads((Path(folder) / "plan.json").read_text(encoding="utf-8"))
    if not isinstance(plan, dict):
        raise ValueError("plan.json 不是一個物件")
    if bad := check_form(plan):
        return [("格式", b) for b in bad], []
    bad, notes = [("說明", b) for b in check_text(plan)], []
    for scene, runs in simulate(plan["change"], pool=pool).items():
        worst, miss = judge(scene, runs)
        bad += [(scene, b) for b in miss]
        late = [r["back"] for r in runs]
        back = "" if "back" not in GOAL["scenes"][scene] or None in late else (
            "，故障一結束就恢復" if max(late) == 0 else f"，故障結束後 {max(late):g} 分鐘恢復")
        notes.append(f"{scene}：買到 {worst['bought']:.0%}，選到座位的買到 {worst['finish']:.0%}，座位圖 {worst['map']:.0%}{back}")
    return bad, notes + reminders(plan["change"])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("用法：uv run python practice-d/score.py <資料夾>")
    where = sys.argv[1]
    try:
        bad, notes = score(where)
    except (OSError, ValueError) as e:
        print(f"{where}：讀不到，沒有評分（{type(e).__name__}）")
        sys.exit(2)
    print(f"{where}：" + (f"{len(bad)} 個問題" if bad else "PASS"))
    for kind, b in bad:
        print(f"  [{kind}] {b}")
    for n in notes:
        print(f"  · {n}")
    sys.exit(1 if bad else 0)
