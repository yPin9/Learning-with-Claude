"""評分器自己有沒有牙齒：弄壞參考解答，每一種都要被抓到；其他合理的答案不能被擋。"""
import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from ch02.text import pad                             # noqa: E402
from score import check_form, check_text, score       # noqa: E402

GOOD = HERE / "solution"
BASE = json.loads((GOOD / "rules.json").read_text(encoding="utf-8"))
BOOKS, DECISION = ((GOOD / n).read_text(encoding="utf-8") for n in ("runbooks.md", "decision.md"))


def run(job):
    d, books, decision = job
    with tempfile.TemporaryDirectory() as t:
        for name, text in (("rules.json", json.dumps(d, ensure_ascii=False)), ("runbooks.md", books), ("decision.md", decision)):
            (Path(t) / name).write_text(text, encoding="utf-8")
        return score(t)[0]


def edit(f, books=BOOKS, decision=DECISION):
    d = deepcopy(BASE)
    f(d)
    return d, books, decision


def drop(*names):
    def f(d):
        assert set(names) <= {r["name"] for r in d["rules"]}
        d["rules"] = [r for r in d["rules"] if r["name"] not in names]
    return f


def put(names, **kw):
    def f(d):
        hit = [r for r in d["rules"] if names is None or r["name"] in names]
        assert hit
        for r in hit:
            r.update({k: v for k, v in kw.items() if k in r})
    return f


def old(names, action):
    def f(d):
        for n in names or d["old"]:
            d["old"][n].update({k: d["old"]["外部探測失敗"][k] for k in ("impact", "look", "first", "owner", "runbook")}, action=action)
    return f


def both(*fs):
    return lambda d: [f(d) for f in fs]


def fixed_gate(d):
    r = next(r for r in d["rules"] if r["name"] == "入場 快")
    for k in ("long_min", "short_min", "burn"):
        del r[k]
    r.update(kind="ratio", window_min=10, above=0.02, min_bad=5)


SELL = ("下單 快", "下單 中", "下單 慢")
CASES = [  # (弄壞什麼, 內容, 應該由哪一類抓到)
    ("刪光：舊的只記錄、沒有新規則", edit(both(old(None, "record"), lambda d: d.update(rules=[]))), "表格"),
    ("有新規則，但門檻高到永遠不響", edit(both(old(None, "record"), put(None, burn=9999, above=1, min_bad=999999))), "重放"),
    ("全部改成開票，沒有一條叫人", edit(both(old(None, "ticket"), put([r["name"] for r in BASE["rules"] if r["kind"] != "release"], action="ticket"))), "考題"),
    ("舊規則全部繼續叫人", edit(old(None, "page")), "重放"),
    ("只留 CPU 繼續叫人", edit(old(["CPU 超過 80%"], "page")), "重放"),
    ("開票的舊規則改成只記錄", edit(old(["批次工作失敗", "磁碟超過 85%"], "record")), "重放"),
    ("下單的分母混進開賣", edit(put(SELL, phase="all")), "考題"),
    ("沒有開賣那一條", edit(drop("開賣下單失敗")), "重放"),
    ("沒有上版檢查", edit(drop("下單上版檢查")), "運氣"),
    ("上版檢查一次失敗就通知", edit(put(["下單上版檢查"], min_bad=1)), "運氣"),
    ("查活動沒有中、慢兩條", edit(drop("查活動 中", "查活動 慢")), "重放"),
    ("沒有入場驗票的規則", edit(drop("入場 快", "入場 慢", "入場指標消失")), "考題"),
    ("沒有「指標消失」", edit(drop("下單指標消失")), "考題"),
    ("下單一有失敗就叫人", edit(put(["下單 快"], burn=1, min_bad=1)), "運氣"),
    ("負責人寫全體", edit(put(["下單 快"], owner="全體")), "內容"),
    ("第一個動作寫請查看", edit(put(["下單 快"], first="請查看")), "內容"),
    ("手冊少一節", edit(lambda d: None, books=BOOKS.replace("## 退版", "## 回滾")), "內容"),
    ("決定書說沒有漏洞", edit(lambda d: None, decision=DECISION.replace("**仍然抓不到的**", "**涵蓋範圍**")), "內容"),
]
FINE = [  # 這些都是合理的答案，要通過
    ("照抄 30 天的 14.4／6／1", edit(lambda d: [r.update(burn={13.44: 14.4, 5.6: 6, 0.93: 1}[r["burn"]]) for r in d["rules"] if r["kind"] == "burn"])),
    ("不做上版檢查，下單快規則降到 6", edit(both(drop("下單上版檢查"), put(["下單 快"], burn=6)))),
    ("查活動的中速改成開票，早上再看", edit(put(["查活動 中"], action="ticket"))),
    ("備份失敗繼續叫人", edit(old(["備份失敗"], "page"))),
    ("入場改用固定比例：10 分鐘超過 2%", edit(fixed_gate)),
]


def leaves(x, path=()):
    if isinstance(x, (dict, list)):
        for k, v in x.items() if isinstance(x, dict) else enumerate(x):
            yield from leaves(v, (*path, k))
    elif path[-1] != "phase":                         # phase 沒寫就是 normal，可以省略
        yield path


def blank(path):
    d = deepcopy(BASE)
    at = d
    for k in path[:-1]:
        at = at[k]
    at[path[-1]] = ""
    return d


def caught(d):
    """清空一格，看表格與內容這兩類有沒有發現；不必重放整個二月。"""
    return bool(check_form(d) or check_text(d, BOOKS, DECISION))


if __name__ == "__main__":
    missed, paths = [], list(leaves(BASE))
    with ProcessPoolExecutor(3) as ex:
        good, *fine = ex.map(run, [(BASE, BOOKS, DECISION)] + [x for _, x in FINE])
        broken = list(ex.map(run, [x for _, x, _ in CASES]))
    assert good == [], f"參考解答自己要先通過：{good}"
    empty = [caught(blank(p)) for p in paths]
    missed += [".".join(map(str, p)) for p, ok in zip(paths, empty) if not ok]
    print(f"[逐一清空 {len(paths)} 個欄位] 沒抓到 {len(missed)} 個" + (f"：{missed}" if missed else ""))
    print(f"[弄壞參考解答] {len(CASES)} 種")
    for (name, _, kind), found in zip(CASES, broken):
        hit = [x for k, x in found if k == kind]
        print("  " + pad(name, 34) + (f"[{kind}] {hit[0]}" if hit else f"沒有抓到（{found[:2]}）"))
        missed += [] if hit else [name]
    print(f"[其他合理的答案，不能被擋] {len(FINE)} 種")
    for (name, _), found in zip(FINE, fine):
        print("  " + pad(name, 34) + ("通過" if not found else f"被擋：{found[0][1]}"))
        missed += [name] if found else []
    lazy = "\n".join(f"## {x}\n1. 處理\n2. 處理\n3. 處理\n" for x in {r["runbook"] for r in BASE["rules"]} | {"外部走不通"})
    lie = deepcopy(BASE)                              # 已知的盲點：有寫，但沒有用
    for r in lie["rules"]:
        r.update(impact="買票的人受到影響", first="依照手冊的步驟依序處理完畢", owner="阿明")
    print("[評分器看不到的] 手冊每一步都寫「處理」、負責人是不存在的人 → " + ("PASS" if not run((lie, lazy, DECISION)) else "有抓到"))
    sys.exit(f"評分器有 {len(missed)} 個問題：{missed}" if missed else 0)
