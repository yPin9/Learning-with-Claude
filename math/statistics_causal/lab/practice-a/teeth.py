"""檢查器有沒有牙齒：從參考解每次弄壞一處，都要變紅；另外列出它抓不到的。"""
import sys
import tempfile
from pathlib import Path

from check import check

HERE = Path(__file__).resolve().parent
CODE, MEMO = (HERE / "solution" / f for f in ("estimators.py", "memo.md"))
CODE, MEMO = CODE.read_text(encoding="utf-8"), MEMO.read_text(encoding="utf-8")
MEAN = 'm, se = x.mean(), x.std(ddof=1) / np.sqrt(len(x))'
CAPS = 'a, b = np.minimum(a, cap), np.minimum(b, cap)'

BROKEN = [  # 名稱、哪一個決定、改程式還是說明、[(原文, 換成)]
    ("拿中位數乘人數，還說是平均", "revenue", "code", [(MEAN, MEAN.replace("x.mean()", "np.median(x)"))]),
    ("偷偷封頂在 P95，沒有說", "revenue", "code", [(MEAN, "x = np.minimum(x, 1157); " + MEAN)]),
    ("刪掉 0 元再取 log 還原", "revenue", "code", [(MEAN, MEAN.replace("x.mean()", "np.exp(np.log(x[x > 0]).mean())"))]),
    ("標準誤忘記開根號", "revenue", "code", [("np.sqrt(len(x))\n    return users", "len(x)\n    return users")]),
    ("答案寫死成上一季的 376", "revenue", "code", [(MEAN, "m, se = 376, 21")]),
    ("拿平均當一般使用者", "typical", "both", [('target="中位數"', 'target="平均"'), ("中位數，排在", "平均，排在"),
                                      ("np.median(s), s[int(np.floor(n / 2 - step))], s[int(np.ceil(n / 2 + step))]", "s.mean(), s.mean() - 1.96 * s.std() / n ** 0.5, s.mean() + 1.96 * s.std() / n ** 0.5")]),
    ("log(x＋1) 平均再還原", "typical", "both", [('target="中位數"', 'target="幾何平均"'), ("np.median(s)", "np.expm1(np.log1p(s).mean())"), ("中位數，排在", "幾何平均，排在"),
                                              ("s[int(np.floor(n / 2 - step))], s[int(np.ceil(n / 2 + step))]", "0, s[-1]")]),
    ("只看有下單的人", "change", "code", [(CAPS, CAPS + "; a, b = a[a > 0], b[b > 0]")]),
    ("大戶整個刪掉，卻說是封頂", "change", "code", [(CAPS, "a, b = a[a < cap], b[b < cap]")]),
    ("兩組各用自己的 P95 封頂", "change", "code", [(CAPS, "a, b = (np.minimum(v, np.quantile(v, 0.95)) for v in (a, b))")]),
    ("封頂線藏在函式裡，宣稱平均", "change", "both", [('target="封頂平均", cap=1157', 'target="平均", cap=None'), (CAPS, "a, b = np.minimum(a, 1157), np.minimum(b, 1157)")]),
    ("遇到團購滿額送會怎樣，說反了", "change", "code", [('swap="負"', 'swap="正"')]),
    ("區間寬到什麼都看不出來", "change", "code", [("d - 1.96 * se, d + 1.96 * se", "d - 9 * se, d + 9 * se")]),
    ("用 1 個標準誤就喊有差", "change", "code", [("d - 1.96 * se, d + 1.96 * se", "d - se, d + se")]),
    ("每組只找 1,000 人", "change", "code", [("n=5_000", "n=1_000")]),
    ("說明書漏寫封頂線", "change", "memo", [("超過 1,157 元的部分不算；1,157 是上一季的 P95，", "超過某條線的部分不算，")]),
    ("說明書的目標和程式不同", "typical", "memo", [("估的是：中位數", "估的是：平均")]),
    ("沒有寫看不到什麼", "revenue", "memo", [("這 400 人如果不是隨機抽的，誤差範圍不會告訴我們。它也只說兩週，不含季節。", "")]),
]
ALLOWED = [  # 少見但說得通，不可以擋
    ("封頂線 1 元：等於比「有沒有下單」", "change", "both", [('cap=1157, n=5_000, swap="負"', 'cap=1, n=1_500, swap="不動"'), ("1,157", "1")]),
]
BLIND = [
    ("理由寫錯", "typical", "memo", [("每個人一票，花七千元的人不該比花三百元的人多幾票", "中位數乘上人數剛好等於總營收")]),
    ("封頂線是看完結果才挑的", "change", "code", [("DECISIONS = {", "# 試過十條封頂線，這條最漂亮\nDECISIONS = {")]),
    ("「什麼時候要換」寫了一件永遠不會發生的事", "revenue", "memo", [("抽查名單裡最大的一位占總額一成以上時，先逐一確認大戶，再談平均。", "公司的使用者變成負的時候，就換一個方法。")]),
]


def run(only, where, swaps, reps=600):
    code, memo = CODE, MEMO
    for old, new in swaps:
        hits = 0
        if where in ("code", "both") and old in code:
            code, hits = code.replace(old, new), 1
        if where in ("memo", "both") and old in memo:
            memo, hits = memo.replace(old, new), 1
        assert hits, f"找不到要弄壞的地方：{old}"
    with tempfile.TemporaryDirectory() as d:
        Path(d, "estimators.py").write_text(code, encoding="utf-8")
        Path(d, "memo.md").write_text(memo, encoding="utf-8")
        return check(d, only=(only,), reps=reps).bad


wrong = 0
print("[要變紅]")
for name, *how in BROKEN:
    bad = run(*how)
    wrong += not bad
    print(f"  {'變紅' if bad else '漏掉'}  {name}" + (f"｜{bad[0]}" if bad else ""))
print(f"  {len(BROKEN)} 種弄壞的方式，漏掉 {wrong} 種")
print("[不可以擋]")
for name, *how in ALLOWED:
    bad = run(*how)
    wrong += bool(bad)
    print(f"  {'放行' if not bad else '誤擋'}  {name}" + (f"｜{bad[0]}" if bad else ""))
print("[已知的盲點] 有問題，檢查器照樣放行")
for name, *how in BLIND:
    bad = run(*how)
    print(f"  {'照樣 PASS' if not bad else '其實有抓到'}  {name}" + (f"｜{bad[0]}" if bad else ""))
sys.exit(bool(wrong))
