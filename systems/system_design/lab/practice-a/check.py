"""檢查練習 A 的設計輸入文件。用法：uv run python practice-a/check.py 檔案.md [更多檔案]
看得到：缺列、斷掉的編號、算錯與漏乘、沒有範圍、處置沒有下文、問了也不會改變做法的問題。
看不到：理由對不對、目標荒不荒謬、處置選得好不好。結束碼：0 通過、1 有問題、2 什麼都沒檢查到。"""
import ast
import operator as op
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")
from ch03 import lint_scenarios
from sdlab import case, costs, doc

E, PER_DAY = case.ELEPHANT, case.ELEPHANT["parcels_per_month"] / case.DAYS
PEAK = PER_DAY * E["peak_day"] * case.PEAK_HOUR_SHARE / 3_600
KEYS = {   # 六題必答：編號 → (題目, 用案例數字算出來的參考值)
    "G1": ("大象平日平均，每秒幾筆事件", PER_DAY * case.EVENTS_PER_PARCEL / 86_400),
    "G2": ("兩邊合計，檔期最忙一小時，每秒幾筆事件", case.per_second(case.EVENTS_PER_PARCEL)[1] + PEAK * case.EVENTS_PER_PARCEL),
    "G3": ("大象檔期最忙一小時，每秒幾則通知", PEAK * case.NOTICES_PER_PARCEL),
    "G4": ("大象每小時輪詢在途包裹，一天幾次 API", PER_DAY * 1.5 * 24),
    "G5": ("大象讓資料庫每月多幾 GB", E["parcels_per_month"] * case.EVENTS_PER_PARCEL * (case.ROW_BYTES + case.INDEX_BYTES) / 1e9),
    "G6": ("合約滿一年終止時，要刪幾筆事件", E["parcels_per_month"] * 12 * case.EVENTS_PER_PARCEL)}
SELF, FACTOR = 0.05, 1.5                      # 自己的算式差 5% 以內；和參考值差 1.5 倍以內
WAYS, LEVELS = ("接受", "改寫", "要問", "拒絕"), ("一級", "二級", "三級", "四級")
OPS = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.Pow: op.pow}
REF = r"(?<![A-Za-z0-9])(?:QS\d+|INC-\d+|S\d\d-A\d+|[EGMNW]\d+)(?!\d)"


def number(text):
    """把「300 萬」「2.9 億」「1,200」讀成數字；讀不懂回 None。"""
    m = re.fullmatch(r"(\d[\d,]*(?:\.\d+)?)\s*(萬|億)?", text.strip())
    return float(m[1].replace(",", "")) * {"萬": 1e4, "億": 1e8, None: 1}[m[2]] if m else None


def compute(text):
    """只認數字、括號與加減乘除次方，不用 eval。讀不懂回 None。"""
    s = text.translate(str.maketrans("＋－−（）", "+--()")).replace("×", "*").replace("÷", "/").replace("^", "**").replace(",", "").replace("`", "")
    s = re.sub(r"(\d+(?:\.\d+)?)\s*(萬|億|%)", lambda m: f"({m[1]}*{dict(萬='1e4', 億='1e8').get(m[2], '0.01')})", s)
    def walk(n):
        if isinstance(n, ast.Expression): return walk(n.body)
        if isinstance(n, ast.BinOp): return OPS[type(n.op)](walk(n.left), walk(n.right))
        if isinstance(n, ast.Constant) and type(n.value) in (int, float): return n.value
        raise ValueError(s)
    try: return walk(ast.parse(s.strip(), mode="eval"))
    except (ValueError, SyntaxError, KeyError, ZeroDivisionError, OverflowError): return None


def pick(tables, column): return [r for t in tables if column in t[0] for r in t]


def known(tables):
    """每一種編號真的存在的有哪些。E、S 看附件與訪談，N 看 Ch 2 的現況表，其餘看這份文件自己的表。"""
    out = {"E": set(), "S": set(), "N": set(re.findall(r"^\| (N\d+) \|", Path("../02-case-and-baseline.md").read_text(encoding="utf-8"), re.M)),
           "INC-": {r["id"] for r in costs.read("incidents.csv")}, "QS": set(), "G": set(), "M": set(), "W": set()}
    for x in lint_scenarios.known(): out[x[0]].add(x)
    for t in tables:
        for r in t:
            k = re.match(r"[A-Z]+", r.get("編號", ""))
            if k and k[0] in ("QS", "G", "M", "W"): out[k[0]].add(r["編號"])
    return out


def refs(text): return re.findall(REF, text)


def estimates(rows, need):
    have = {r["編號"]: r for r in rows}
    for k, (title, _) in KEYS.items(): need(k in have, f"粗估缺 {k}：{title}")
    for k, r in have.items():
        lo, mid, hi = (number(r.get(c, "")) for c in ("最低", "最可能", "最高")); got = compute(r.get("算式", ""))
        if not need(None not in (lo, mid, hi), f"{k} 的最低、最可能、最高要是三個數字"): continue
        need(lo <= mid <= hi, f"{k} 的三個數字順序不對"); need(hi >= lo * 1.1, f"{k} 的範圍不到一成，等於假裝確定")
        if need(got is not None, f"{k} 的算式讀不懂，只能有數字與四則運算：{r.get('算式')}"):
            need(abs(got - mid) <= SELF * abs(got), f"{k} 的算式算出 {got:,.1f}，表上寫 {mid:,.1f}")
        if k in KEYS: need(KEYS[k][1] / FACTOR <= mid <= KEYS[k][1] * FACTOR, f"{k} 和案例數字差超過 {FACTOR} 倍，多半是漏乘或單位錯")
        need(refs(r.get("依據", "")) or "我猜的" in r.get("依據", ""), f"{k} 沒有依據，也沒有承認是猜的")
        need(r.get("拿來排除什麼"), f"{k} 沒寫拿來排除什麼；不排除任何東西就不必估")


def check(path):
    path = Path(path); r = doc.Report(path.name); need = r.need
    if not path.exists(): return r
    text = path.read_text(encoding="utf-8"); T = doc.tables(text)
    if not T: return r
    # 一、情境：沿用 Ch 3 的檢查器
    qs = pick(T, "刺激"); s = lint_scenarios.check(path); r.checked += s.checked; r.bad += s.bad
    need(len(qs) >= 6, f"情境只有 {len(qs)} 條，至少 6 條")
    fresh = [q for q in qs if int((re.findall(r"\d+", q.get("編號", "")) or [0])[0]) >= 7]
    need(len(fresh) >= 2, "Ch 3 沒寫過的情境（QS7 起）至少 2 條")
    for e in ("E5", "E6"): need(any(e in refs(q.get("依據", "")) for q in qs), f"沒有任何情境處理 {e}")
    # 二、粗估
    gs = pick(T, "算式"); estimates(gs, need)
    # 三、分級
    lv = pick(T, "級別"); need(len(lv) >= 5, f"分級只有 {len(lv)} 列，至少 5 列")
    for x in lv:
        n = x.get("資料與用途", ""); need(x["級別"] in LEVELS, f"「{n}」的級別要是{'、'.join(LEVELS)}")
        for c in ("錯了誰付錢", "晚多久有人打電話", "收不回來的動作", "依據"): need(x.get(c), f"「{n}」缺「{c}」")
    for word, want in (("貨款", "一級"), ("已退回", "二級")): need(any(word in x.get("資料與用途", "") and x["級別"] == want for x in lv), f"{word}應該有一列是{want}")
    need(len({x["級別"] for x in lv}) >= 3, "幾乎每一列都同一級，等於沒有分級")
    # 四、處置
    ds = pick(T, "處置"); asks = {q["編號"]: q for q in pick(T, "問誰")}
    for i in range(1, 11): need(sum(d.get("條文") == f"E{i}" for d in ds) == 1, f"E{i} 要剛好有一列處置")
    for d in ds:
        n, way, to = d.get("條文", ""), d["處置"], refs(d.get("對到", ""))
        need(way in WAYS, f"{n} 的處置要是{'、'.join(WAYS)}"); need(len(d.get("寫成什麼", "")) >= 12, f"{n} 沒寫清楚處置的內容")
        if way == "要問": need(any(x in asks for x in to), f"{n} 寫了要問，但沒有對到任何一個問題")
        else: need(to, f"{n} 沒有對到任何情境、粗估或依據")
        if way == "改寫": need(re.search(r"\d", d.get("寫成什麼", "")), f"{n} 改寫之後還是沒有數字")
        if n == "E10": need(way != "接受" and "待算" in d.get("寫成什麼", ""), "E10 還沒有人算過成本，不能接受，要寫「待算」")
    # 五、問題
    five = [q for q in asks.values() if "Morris" in q["問誰"]]; need(len(five) == 5, f"問 Morris 的問題有 {len(five)} 個，要剛好 5 個")
    for k, q in asks.items():
        a, b = q.get("答甲，我們就", ""), q.get("答乙，我們就", "")
        need(a and b and a != b, f"{k} 兩種答案的後續一樣或沒寫，這題不必問"); need(re.search(r"\d+/\d+", q.get("期限", "")), f"{k} 沒有期限")
        need(any(x[0] == "E" for x in refs(q.get("來自", ""))), f"{k} 沒說來自哪一條條文")
    # 六、會改變架構的三條
    ar = pick(T, "刪掉的做法"); need(len({x.get("條文") for x in ar}) == len(ar) == 3, f"會改變架構的要剛好 3 條，現在 {len(ar)} 條")
    for x in ar:
        n = x.get("條文", ""); need(x["刪掉的做法"], f"{n} 沒刪掉任何做法，就不算改變架構")
        need(re.search(r"\d", x.get("數字變成多少會翻案", "")), f"{n} 沒寫數字變成多少會翻案")
    # 所有編號都要存在
    ok = known(T)
    for x in sorted(set(refs(text))): need(x in ok[re.match(r"[A-Z]+-?", x)[0] if x[:3] == "INC" else re.match(r"[A-Z]+", x)[0]], f"引用了不存在的 {x}")
    if ds: print(f"  處置：{'、'.join(f'{w} {sum(d["處置"] == w for d in ds)}' for w in WAYS)}；全文寫了 {text.count('我猜的')} 次「我猜的」")
    return r


if __name__ == "__main__": doc.run(check)
