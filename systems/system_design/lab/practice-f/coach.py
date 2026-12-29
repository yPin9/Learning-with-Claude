"""一個人練習時的面試官：到了那一分鐘才把問題印出來。用法：uv run python practice-f/coach.py [--flip 1|2]
--fast 只印每個問題出現的時間，不印內容，免得還沒考就看到題目。"""
import argparse
import csv
import sys
import time


def cards(flip):
    rows = list(csv.DictReader(open("practice-f/script.csv", encoding="utf-8")))
    return [(int(r["minute"]), r["kind"], r["text"]) for r in rows if r["flip"] in ("", str(flip))]


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--fast", action="store_true"); a.add_argument("--flip", type=int, choices=(1, 2), default=1); a = a.parse_args()
    began = time.monotonic()
    for minute, kind, text in cards(a.flip):
        if a.fast: print(f"  {minute:02d}:00  {kind}"); continue
        try: time.sleep(max(0, began + minute * 60 - time.monotonic()))
        except KeyboardInterrupt: sys.exit("\n中途停了。這一場不算，但前面錄到的還是可以拿來看。")
        print(f"\a\n[{minute:02d}:00] {kind}\n  {text}", flush=True)
