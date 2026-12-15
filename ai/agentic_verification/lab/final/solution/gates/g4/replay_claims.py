"""第 4 關的分流：重跑 reviewer 給的 example，分別在候選版與參考實作上跑（Ch 30：reviewer 的反例要實跑，不能照單全收）。

這一份是 t01 那次 review 的三則意見（lab/runs/final/gauntlet-t01/g4/triage.tsv）專用的；換了候選或意見，CASES 要重寫。
大指數的匯率在子行程裡跑、設逾時：1E+999999999（reviewer 原本的例子）要配置數百 MB 的整數，這裡用縮小的指數看趨勢。
用法：python -I -B replay_claims.py <候選版 src> <參考實作 src> [--timeout 30]
"""

import argparse
import subprocess
import sys
import time

CASES = {
    "C1 prefs 的值是 list": "from tabsplit.ledger import settle_ledger; settle_ledger([], 'USD', {}, {'bob': ['EUR']})",
    "C2 base 是 list": "from tabsplit.ledger import ledger_balances; ledger_balances([], ['USD'], {})",
}
for e in (5_000, 5_000_000, 50_000_000):
    CASES[f"C3 匯率 1E+{e}"] = (
        "from decimal import Decimal; from tabsplit.ledger import ledger_balances; from tabsplit.parse import parse_line; "
        f"ledger_balances([parse_line('bob paid 100 JPY for alice,bob')], 'USD', {{'JPY': Decimal('1E+{e}')}})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cand")
    ap.add_argument("ref")
    ap.add_argument("--timeout", type=int, default=30)
    a = ap.parse_args()
    for who, src in (("候選版", a.cand), ("參考實作", a.ref)):
        for name, code in CASES.items():
            t = time.time()
            try:
                r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys; sys.path.insert(0, {src!r}); {code}"],
                                   capture_output=True, text=True, timeout=a.timeout)
                out = (r.stderr.strip().splitlines() or ["沒有例外，正常回傳"])[-1]
            except subprocess.TimeoutExpired:
                out = f"逾時（> {a.timeout} 秒）"
            print(f"{who:<5} {name:<18} {time.time() - t:6.2f}s  {out[:80]}", flush=True)


if __name__ == "__main__":
    main()
