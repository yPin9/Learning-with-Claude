"""檢查三張審查卡：check.py 資料夾（裡面要有 a.json、b.json、c.json）
先看有沒有填好（沒填好不評分），再對答案扣分。放過和冤枉都扣，權重在 key.py，是本課設定。
結束碼：0 通過、1 沒填好或沒通過、2 讀不到檔案。"""
import json
import math
import re
import sys
from functools import lru_cache
from pathlib import Path

from case import ACTIONS, FINALS, HERE, REPORTS

sys.path.append(str(HERE.parent / "ch41"))
import key as K  # noqa: E402
from questions import QUESTIONS  # noqa: E402
from review import problems, verdict  # noqa: E402

FILES = dict(zip("甲乙丙", ("a.json", "b.json", "c.json")))
IDS = [q[0] for q in QUESTIONS]
num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)  # noqa: E731


@lru_cache(None)
def family(name):
    return list(K.recalc(name).values())


def form(card):
    """只看有沒有填，不看對不對。前半借用 Ch 41 的 review.py。"""
    got = card.get("answers") or {}
    blank = [q for q in IDS if not (got.get(q) or {}).get("mark")]
    bad = [f"還沒答：{'、'.join(blank)}"] if blank else problems(card)
    if card.get("final") not in FINALS: bad.append(f"final 要是 {'、'.join(FINALS)} 之一")
    if card.get("action") not in ACTIONS: bad.append(f"action 要是 {'、'.join(ACTIONS)} 之一")
    if card.get("key") not in IDS: bad.append("key 要填一題的編號：最能決定這份命運的那一題")
    notes = card.get("comments") or []
    if not 1 <= len(notes) <= 3: bad.append("comments 要 1～3 點")
    for c in notes:
        if not re.search(r"\d", c) and "？" not in c: bad.append(f"意見裡沒有數字也沒有問句，作者不知道要查什麼：「{c[:20]}」")
    if len(card.get("good") or "") < 10: bad.append("good 要寫出這份做對了什麼")
    if card.get("final") == "有條件可簽" and not card.get("conditions"): bad.append("有條件可簽，但沒有寫條件")
    if not blank and card.get("final") in FINALS and card["final"] != verdict(card)[0] and len(card.get("why") or "") < 10:
        bad.append(f"照清單的規則是「{verdict(card)[0]}」，你寫「{card['final']}」。可以，但要在 why 寫理由")
    if not num((card.get("drill") or {}).get("value")): bad.append("drill 沒有數字")
    if not all(num((card.get("recalc") or {}).get(k)) for k in ("est", "lo", "hi")): bad.append("recalc 要有 est、lo、hi")
    return bad


def grade(name, card):
    """回傳 [(扣分項目, 說明)] 與結論（放過、冤枉、相反但有依據、一致）。"""
    A, out, marks = K.ANSWERS[name], [], {q: card["answers"][q]["mark"] for q in IDS}
    # 倒水
    d, hit = card["drill"], False
    try:
        e, vital, raw = K.drill(name, d)
        right = abs(d["value"] - e.est) <= (K.TOL[name] if d["kind"] != "slope" else 0.1)
        hit = right and vital
        if not right:
            mixed = name == "乙" and abs(d["value"] - raw) <= K.TOL[name]
            out.append(("倒水的數字", f"填 {d['value']:+g}，照你寫的檢查重做是 {e.est:+.1f}" + ("；你把九格混在一起比，報告是同一格裡比" if mixed else "")))
        elif not vital and A["wrong"]:
            out.append(("倒水的數字", "數字對，但這個檢查碰不到這份報告的弱點，或兩段隔得太近、看不清楚"))
    except ValueError as err:
        out.append(("倒水的數字", str(err)))
    # 重算
    r, fam = card["recalc"], family(name)
    se = max(f.se for f in fam)
    wide = (r["hi"] - r["lo"]) / 2
    solid = (min(f.est for f in fam) - 0.6 * se <= r["est"] <= max(f.est for f in fam) + 0.6 * se and r["lo"] < r["est"] < r["hi"]
             and 0.5 * min(f.hi - f.lo for f in fam) / 2 <= wide <= 1.6 * max(f.hi - f.lo for f in fam) / 2)
    if not solid:
        out.append(("重算的數字", f"填 {r['est']:+g}（{r['lo']:g}～{r['hi']:g}），和站得住腳的幾種做法都對不上"))
    # 結論
    final, act, sure = card["final"], card["action"], hit and solid
    said = "一致"
    if A["wrong"] and final != "退回":
        said = "相反但有依據" if final == "有條件可簽" and act != "照提案做" and sure else "放過"
        out.append((said, f"寫「{final}，{act}」" + ("；錯找到了，也沒有照提案做，只是該不該叫退回，看法不同" if said != "放過" else "")))
    elif A["wrong"] and not ((card["key"] in A["key"] or (card["key"] == "C2" and hit)) and marks[card["key"]] in ("no", "ask")):
        out.append(("退對了，理由不對", f"決定命運的一題寫 {card['key']}，作者修好它，錯還在"))
    elif not A["wrong"] and final == "退回":
        said = "相反但有依據" if act == "縮小範圍做" and sure else "冤枉"
        out.append((said, f"寫「退回，{act}」" + ("；重算也支持提案，你選擇先做小的" if said != "冤枉" else "")))
    elif not A["wrong"] and (final == "可簽" or marks["A4"] not in ("no", "ask")):
        out.append(("過頭的話沒擋", "分析對，建議裡有一句超出資料"))
    # 逐題
    out += [("冤枉一題", f"{q} 說不過，但報告或資料可以證明沒問題") for q in IDS if q in A["sound"] and marks[q] == "no"]
    out += [("漏掉一題", f"{q} 寫了{'過' if marks[q] == 'ok' else '不適用'}") for q in sorted(A["flawed"]) if marks[q] in ("ok", "na")]
    asks = [q for q in IDS if marks[q] == "ask"]
    if len(asks) > 3: out.append(("把問題丟回去", f"{len(asks)} 題寫「要問」，有些報告裡就有答案"))
    return out, said


def load(folder):
    cards = {}
    for name, f in FILES.items():
        cards[name] = json.loads((Path(folder) / f).read_text(encoding="utf-8"))
    return cards


def run(cards, say=print):
    """回傳 (通過, 分數, {報告: 結論})。沒填好時分數是 None。"""
    bad = {n: form(c) for n, c in cards.items()}
    if any(bad.values()):
        say("還沒填好，不評分：")
        for n, b in bad.items():
            for x in b: say(f"  {n}　{x}")
        return False, None, {}
    total, ends = 100, {}
    for n, c in cards.items():
        items, ends[n] = grade(n, c)
        say(f"[{n}] {c['final']}，{c['action']}　{REPORTS[n]['claim']}")
        for what, why in items:
            total -= K.PRICE[what]
            say(f"  −{K.PRICE[what]:<2} {what}：{why}")
        if not items: say("  沒有扣分")
    total = max(total, 0)
    count = lambda k: sum(v == k for v in ends.values())  # noqa: E731
    ok = total >= K.PASS and not count("放過") and not count("冤枉")
    say(f"{'PASS' if ok else 'FAIL'} {total} 分；放過 {count('放過')} 份、冤枉 {count('冤枉')} 份（通過要 {K.PASS} 分以上，而且兩個都是 0）")
    return ok, total, ends


if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit("用法：check.py 資料夾")
    try:
        cards = load(sys.argv[1])
    except (OSError, json.JSONDecodeError) as e:
        print(f"ERROR 讀不到審查卡：{e}"); sys.exit(2)
    try:
        sys.exit(0 if run(cards)[0] else 1)
    except (AttributeError, KeyError, TypeError) as e:
        print(f"ERROR 審查卡的格式不對，和 starter 對一下：{type(e).__name__} {e}"); sys.exit(2)
