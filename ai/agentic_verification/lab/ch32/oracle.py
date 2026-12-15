"""規格檢查器：給一份修法的樹與一組輸入，實跑 tabsplit 的函式，回傳結果與違反的條款。

- allocate：docstring 規格 1–3（總和守恆、同權重差 ≤ 1、負數同樣成立）
- convert（跨幣別）：精確值 minor × rate × 10^shift 四捨六入五成雙到整數；精確值用 Fraction 算，不經過 Decimal context
harness 用它判定 verifier 交出的反例。它只執行 tabsplit 的程式，不執行任何 agent 寫的程式碼。
用法（單獨）：python oracle.py <tree> <total> <currency> <weights-json>
"""

import json
import os
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import subprocess
import sys

CURRENCIES = {"USD", "EUR", "JPY", "KWD"}
MAX_PARTICIPANTS = 50

RUNNER = r"""
import json, sys
sys.path.insert(0, sys.argv[1] + "/src")
from tabsplit.allocate import allocate
from tabsplit.money import Money
total, cur, weights = int(sys.argv[2]), sys.argv[3], json.loads(sys.argv[4])
try:
    out = [int(s.minor) for s in allocate(Money(total, cur), weights)]
    print(json.dumps({"ok": out}))
except Exception as e:
    print(json.dumps({"err": f"{type(e).__name__}: {e}"}))
"""


def in_domain(total, currency, weights) -> bool:
    return (isinstance(total, int) and not isinstance(total, bool) and currency in CURRENCIES
            and isinstance(weights, list) and 0 < len(weights) <= MAX_PARTICIPANTS
            and all(isinstance(w, int) and not isinstance(w, bool) and w >= 0 for w in weights)
            and sum(weights) > 0)


def violations(total, weights, out) -> list[int]:
    v = []
    if sum(out) != total:
        v.append(1)
    for weight in set(weights):
        group = [s for s, x in zip(out, weights) if x == weight]
        if max(group) - min(group) > 1:
            v.append(2)
            break
    return v


def run(tree, total, currency, weights) -> dict:
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
    p = subprocess.run([sys.executable, "-I", "-c", RUNNER, str(tree), str(total), currency, json.dumps(weights)],
                       capture_output=True, text=True, env=env, timeout=60)
    if p.returncode:
        return {"err": p.stderr.strip().splitlines()[-1]}
    return json.loads(p.stdout)


if __name__ == "__main__":
    tree, total, cur, w = sys.argv[1], int(sys.argv[2]), sys.argv[3], json.loads(sys.argv[4])
    r = run(tree, total, cur, w)
    print(r, "違反規格", violations(total, w, r["ok"]) if "ok" in r else "（例外）")


EXPONENT = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}
FX_RUNNER = r"""
import json, sys
from decimal import Decimal
sys.path.insert(0, sys.argv[1] + "/src")
from tabsplit.fx import convert
from tabsplit.money import Money
minor, src, to, rate = int(sys.argv[2]), sys.argv[3], sys.argv[4], Decimal(sys.argv[5])
try:
    r = convert(Money(minor, src), to, rate)
    print(json.dumps({"ok": int(r.minor) if isinstance(r, Money) else repr(r)}))
except Exception as e:
    print(json.dumps({"err": f"{type(e).__name__}: {e}"}))
"""


def fx_in_domain(minor, src, to, rate) -> bool:
    if not (isinstance(minor, int) and not isinstance(minor, bool) and src in EXPONENT and to in EXPONENT and src != to):
        return False
    try:
        d = Decimal(str(rate))
    except InvalidOperation:
        return False
    return d.is_finite() and d > 0


def fx_expected(minor, src, to, rate) -> int:
    exact = Fraction(minor) * Fraction(Decimal(str(rate))) * Fraction(10) ** (EXPONENT[to] - EXPONENT[src])
    return round(exact)  # Fraction 的 round() 是精確的五成雙


def fx_run(tree, minor, src, to, rate) -> dict:
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
    p = subprocess.run([sys.executable, "-I", "-c", FX_RUNNER, str(tree), str(minor), src, to, str(rate)],
                       capture_output=True, text=True, env=env, timeout=60)
    if p.returncode:
        return {"err": p.stderr.strip().splitlines()[-1]}
    return json.loads(p.stdout)
