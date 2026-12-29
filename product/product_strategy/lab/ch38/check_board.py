"""檢查董事會的一頁：先說要決定什麼、壞消息在前、成績單不換尺、每個數字重算得出來。
用法：python ch38/check_board.py [--show|--numbers] 稿子.md
--show：印出董事看到的樣子（標籤藏在註解裡，印出來看不到）；--numbers：只重算數字，給問答稿用
數字後面接註解：「286 萬<!--月費@2026-12-->」。名字見 metrics.py。只查對不對得上，查不出你藏了什麼。"""
import re, sys
from pathlib import Path
from metrics import FIXED, SHOW, TRAPS, lookup

NUM = r"(?:−|-)?\d[\d,]*(?:\.\d+)?"; UNIT = r"\s?(個月|萬|%|家|倍)"; TAG = r"<!--(.+?)-->"
ORDER = ["請董事會決定", "壞消息", "成績單", "年底會剩多少", "已經決定的", "還不知道的", "附錄：數字怎麼算"]
val = lambda s: float(s.replace(",", "").replace("−", "-"))
near = lambda text, true: abs(val(text) - true) <= .5 * 10 ** -len(text.partition(".")[2]) + 1e-6      # 容許寫到的那一位四捨五入
clean = lambda t: re.sub(TAG, "", t)


def guess(num, unit):
    """沒有標籤的數字，看看是不是某個會說錯話的算法算出來的。"""
    for k, (u, why, f) in TRAPS.items():
        for q in ("2026-12", "2026-11", "2026-09"):
            if u == unit and abs(val(num)) > 1 and near(num.lstrip("−-"), abs(f(q))): return f"，和「{k}」在 {q} 的結果一樣：{why}"
    return ""


def numbers(body):
    """逐一重算。回傳 (問題, 用到的名字)。"""
    bad, used = [], set(); body = re.sub(r"20\d\d-\d\d-\d\d", "", body)                 # 完整日期不必有標籤
    for m in re.finditer(rf"(20\d\d-\d\d|{NUM})({UNIT})?({TAG})?", body):
        num, unit, tag = m[1], m[3] or "", m[5]
        if not tag:
            if unit: bad.append(f"「{num} {unit}」沒有標籤，別人重算不了{guess(num, unit)}")
            continue
        try: u, true, _, trap = lookup(tag)
        except KeyError: bad.append(f"沒有「{tag}」這個算法"); continue
        name = tag.partition("@")[0]; used.add(name); line = body[body.rfind("\n", 0, m.start()) + 1:].partition("\n")[0]
        if trap and not (line.lstrip("- ").startswith("更正") or line.endswith("？")): bad.append(f"「{num} {unit}」用的是「{tag}」：{TRAPS[name][1]}。只能出現在「更正」那一行，或對方的問句裡")
        if unit != u: bad.append(f"「{tag}」的單位是{u or '沒有單位'}，稿子寫「{unit or '沒有單位'}」")
        elif not (num == true if isinstance(true, str) else near(num, true)): bad.append(f"「{tag}」重算是 {true if isinstance(true, str) else f'{true:,.1f}'}，稿子寫 {num}")
    return bad, used


def check(text):
    if not text.strip(): return ["檔案是空的"]
    bad = []; part = re.split(r"^## (.+)$", text, flags=re.M); sec = {k.strip(): b.strip() for k, b in zip(part[1::2], part[2::2])}; have = [k for k in sec if k in ORDER]
    bad += [f"沒有「{k}」這一段" for k in ORDER if not sec.get(k)]
    if have and have[0] != ORDER[0]: bad.append("第一段不是「請董事會決定」，董事要讀到後面才知道你要什麼")
    if {"壞消息", "成績單"} <= set(have) and have.index("壞消息") > have.index("成績單"): bad.append("壞消息排在成績單後面")
    ask = [x for x in sec.get(ORDER[0], "").splitlines() if re.match(r"\d\. ", x)]
    if not 1 <= len(ask) <= 3: bad.append(f"要決定的事有 {len(ask)} 件，一到三件才談得完")
    for x in ask:
        if not re.search(r"(?<!不)(同意|核准|選擇)", x): bad.append(f"看不出要董事做什麼：{clean(x)[:18]}…")
        if not re.search(r"不同意(的話|，|就)", x): bad.append(f"沒有寫不同意會怎樣：{clean(x)[:18]}…")
    body = "\n".join(f"## {k}\n{b}" for k, b in sec.items() if k != ORDER[-1]) or text; wrong, used = numbers(body); bad += wrong
    rows = {}
    for x in sec.get("成績單", "").splitlines():
        t = re.findall(TAG, x)
        if x.startswith("|") and t:
            if len({k.partition("@")[0] for k in t}) > 1: bad.append(f"成績單同一列換了尺：{'、'.join(t)}")
            elif [k.partition("@")[2] for k in t] != list(SHOW): bad.append(f"成績單「{t[0].partition('@')[0]}」的三欄要是 {'、'.join(SHOW)}")
            rows[t[0].partition("@")[0]] = x
    if sec.get("成績單"): bad += [f"成績單少了固定的一列：{k}" for k in FIXED if k not in rows]
    told = {k for x in re.findall(r"^- ([^：]+)：\S", sec.get(ORDER[-1], ""), re.M) for k in x.split("、")}
    if lost := sorted(used - told): bad.append(f"附錄沒有說明：{'、'.join(lost)}")
    bad += [f"不知道的事要寫誰、哪天會知道：{x[:16]}…" for x in sec.get("還不知道的", "").splitlines() if x.startswith("- ") and not re.search(r"→.*\d{4}-\d\d-\d\d", x)]
    if "決定" not in sec.get("還不知道的", "決定"): bad.append("還不知道的：沒有一條說知道了以後會不會改變決定")
    if (n := len(re.sub(r"\s", "", clean(body)))) > 1100: bad.append(f"附錄以外有 {n} 字，超過 1,100 字")
    return bad


if __name__ == "__main__":
    files = [a for a in sys.argv[1:] if not a.startswith("--")]; fail = 0
    if not files: sys.exit(__doc__)
    for a in files:
        text = Path(a).read_text(encoding="utf-8") if Path(a).is_file() else ""; bad = (numbers(text)[0] if text.strip() else ["檔案是空的"]) if "--numbers" in sys.argv else check(text); fail += bool(bad)
        if "--show" in sys.argv: print(clean(text))
        else: print(f"{Path(a).name}：" + (f"不通過，{len(bad)} 個問題" if bad else "通過")); [print("  ✗ " + x) for x in bad]
    sys.exit(1 if fail else 0)
