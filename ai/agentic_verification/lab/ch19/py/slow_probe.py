"""第三種預言：時間。parse_amount 對大指數的耗時（單位：秒，每次略有不同）。"""
import sys
import time

from tabsplit.money import parse_amount

for text in sys.argv[1:]:
    t0 = time.perf_counter()
    try:
        m = parse_amount(text, "USD")
        out = f"ok, minor 有 {m.minor.bit_length()} 個位元"
    except Exception as e:  # noqa: BLE001 — 這裡就是要看丟出什麼
        out = f"{type(e).__module__}.{type(e).__qualname__}"
    print(f"{text:>10}  {time.perf_counter() - t0:7.3f}s  {out}")
