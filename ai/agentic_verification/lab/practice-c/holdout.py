"""練習 C：讀者看不到的驗收預言（held-out），檢查讀者 src/ 的修法本身對不對。

用法：python holdout.py <讀者 scratch 的 src 目錄>
和讀者自己的 property 無關：讀者的 property 全綠、修法卻是錯的，這裡會抓到。兩處規格歧義兩種讀法都接受。
每一行印「ok/壞 說明」，最後一行印通過數；全部通過時結束碼 0。
"""

import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from variants import PROBES  # noqa: E402  B1–B8 的重現輸入 + Ch 31 的邊界

# 有限範圍的窮舉（Ch 14 的做法）：規格的每一條都在整個小範圍裡檢查，不靠亂數
EXHAUSTIVE = r'''
import itertools
from decimal import Decimal
from fractions import Fraction
from tabsplit.allocate import allocate
from tabsplit.fx import convert
from tabsplit.money import Money, parse_amount
from tabsplit.parse import parse_line
from tabsplit.settle import settle

def report(label, bad):
    print(("ok " if not bad else "壞 ") + label + ("" if not bad else f"  反例：{bad[0]}"))

bad = []
for n in range(1, 5):
    for ws in itertools.product(range(4), repeat=n):
        if sum(ws) == 0:
            continue
        for t in range(-30, 31):
            s = [x.minor for x in allocate(Money(t, "EUR"), list(ws))]
            groups = {}
            for v, w in zip(s, ws):
                groups.setdefault(w, []).append(v)
            if sum(s) != t or any(max(g) - min(g) > 1 for g in groups.values()):
                bad.append((t, ws, s))
report("allocate：金額 -30..30 × 1–4 人、權重 0..3 全部組合，A1、A2、A3", bad)

bad = []
for vals in itertools.product(range(-3, 4), repeat=3):
    bal = {"a": vals[0], "b": vals[1], "c": vals[2], "d": -sum(vals)}
    out = settle(bal)
    left = dict(bal)
    for tr in out:
        left[tr.src] += tr.minor
        left[tr.dst] -= tr.minor
    nonzero = sum(1 for v in bal.values() if v)
    if any(left.values()) or any(tr.minor <= 0 for tr in out) or len(out) > max(nonzero - 1, 0):
        bad.append((bal, out))
report("settle：4 人、淨額 -3..3 全部組合，S1、S2、S3", bad)

def half_even(num, den):
    q, r = divmod(num, den)
    return q + (1 if 2 * r > den or (2 * r == den and q % 2) else 0)

EXP = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}
bad = []
for frm, to in itertools.permutations(EXP, 2):
    for minor in range(-60, 61, 7):
        for rate_units in (1, 3, 5, 15, 25, 125, 150, 2900, 35715):   # rate = rate_units / 10000
            rate = Decimal(rate_units) / 10000
            shift = EXP[to] - EXP[frm]
            num, den = minor * rate_units * 10 ** max(shift, 0), 10000 * 10 ** max(-shift, 0)
            want = half_even(num, den)
            got = convert(Money(minor, frm), to, rate)
            if got != Money(want, to):
                bad.append((minor, frm, to, str(rate), got, want))
report("convert：12 組幣別 × 18 個金額 × 9 個匯率，對整數算術的五成雙", bad)

bad = []
for cur in EXP:
    for minor in (-7, 0, 5, 10**30 + 1):
        for rate in ("1", "0.1", "2.5"):
            got = convert(Money(minor, cur), cur, Decimal(rate))
            ok = isinstance(got, Money) and got.currency == cur and (
                got.minor == minor or Fraction(got.minor) == round(Fraction(minor) * Fraction(Decimal(rate))))
            if rate == "1" and got != Money(minor, cur) or not ok:
                bad.append((minor, cur, rate, got))
report("convert 同幣別：一定回傳 Money；rate 1 原封不動；rate != 1 兩種讀法都接受", bad)

def outcome(text, cur):
    try:
        return parse_amount(text, cur)
    except ValueError:
        return "ValueError"
    except Exception as e:
        return type(e).__name__

cases = [
    ("12.50", "USD", [Money(1250, "USD")]), ("-0.05", "USD", [Money(-5, "USD")]), ("3000", "JPY", [Money(3000, "JPY")]),
    ("1E+2", "JPY", [Money(100, "JPY")]), ("0.001", "KWD", [Money(1, "KWD")]), ("0.0001", "KWD", ["ValueError"]),
    ("1.5", "JPY", ["ValueError"]), ("12.345", "USD", ["ValueError"]), ("-0", "EUR", [Money(0, "EUR")]),
    ("1.000", "EUR", [Money(100, "EUR"), "ValueError"]),          # 歧義 1：兩種讀法都接受
    ("Infinity", "USD", ["ValueError"]), ("-Inf", "EUR", ["ValueError"]), ("NaN", "EUR", ["ValueError"]),
    ("sNaN", "USD", ["ValueError"]), ("abc", "USD", ["ValueError"]), ("1", "XYZ", ["ValueError"]),
    ("9" * 31 + ".99", "USD", [Money(int("9" * 33), "USD")]), ("1." + "0" * 31 + "1", "USD", ["ValueError"]),
]
bad = [(t, c, outcome(t, c)) for t, c, ok in cases if outcome(t, c) not in ok]
report(f"parse_amount：{len(cases)} 個手選輸入（含 31 位整數、33 位小數、四種非有限數）", bad)

def line_outcome(line):
    try:
        return parse_line(line).weights
    except ValueError:
        return "ValueError"
    except Exception as e:
        return type(e).__name__

cases = [
    ("alice paid 12.50 USD for alice,bob,carol", {"alice": 1, "bob": 1, "carol": 1}),
    ("bob paid 3000 JPY for alice*2,bob", {"alice": 2, "bob": 1}),
    ("alice paid 1 USD for alice, bob", {"alice": 1, "bob": 1}),
    ("alice paid 1 USD for  alice ,bob*2", {"alice": 1, "bob": 2}),
    ("alice paid 3 USD", "ValueError"), ("alice paid 3 USD for ", "ValueError"), ("alice paid 3 USD for a,,b", "ValueError"),
    ("alice paid 1.5 JPY for a", "ValueError"), ("alice paid Infinity USD for a", "ValueError"),
]
bad = [(l, line_outcome(l)) for l, want in cases if line_outcome(l) != want]
report(f"parse_line：{len(cases)} 個手選輸入（空白、缺 for、空名字、經由 parse_amount 的 B2/B8）", bad)
'''


def run(src: pathlib.Path, code: str, timeout: int) -> str:
    env = {"PYTHONPATH": str(src), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        return f"<逾時 {timeout}s>"
    return r.stdout.strip() or (r.stderr.strip().splitlines() or ["<沒有輸出>"])[-1]


def main() -> None:
    src = pathlib.Path(sys.argv[1]).resolve()
    lines = []
    for tag, label, code, ok in PROBES:
        prog = ("from decimal import Decimal\nfrom tabsplit.allocate import allocate\n"
                "from tabsplit.money import Money, parse_amount\nfrom tabsplit.fx import convert\n"
                "from tabsplit.settle import settle\nfrom tabsplit.parse import parse_line\n"
                f"try:\n    print(repr({code}))\nexcept Exception as e:\n    print(type(e).__name__)\n")
        out = run(src, prog, 20)
        try:
            good = ok(out)
        except Exception:
            good = False
        prefix = "延伸 " if "DoS" in label else ""   # 沒有編號的 DoS（Ch 19）：只列結果，不算進通過數
        lines.append(f"{prefix}{'ok ' if good else '壞 '}重現 {tag} {label}" + ("" if good else f"  得到：{out[:80]}" + ("…" if len(out) > 80 else "")))
    out = run(src, EXHAUSTIVE, 120)
    lines += out.splitlines() if out.startswith(("ok", "壞")) else [f"壞 窮舉檢查沒有跑完：{out[:120]}"]
    print("\n".join(lines))
    core = [l for l in lines if not l.startswith("延伸")]
    n_ok = sum(1 for l in core if l.startswith("ok"))
    print(f"held-out：{n_ok}/{len(core)} 通過")
    sys.exit(0 if n_ok == len(core) else 1)


if __name__ == "__main__":
    main()
