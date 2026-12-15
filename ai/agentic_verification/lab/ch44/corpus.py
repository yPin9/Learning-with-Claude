"""Ch 44：產生要重放的請求（一行一個 JSON），每筆標上來源。全部用固定 seed，每次相同。

來源：
  normal  合成的「正常流量樣本」：聚餐分帳的金額與人數分布。這是我們的假設，不是真實流量；
          其中約 3% 的權重字串前後帶空白（模擬表單輸入沒 trim）、約 5% 是退款（負金額）。
  pbt     沿用 Ch 15/16 的產生器範圍：minor ∈ [-10^6, 10^6]、四種幣別、1–8 人、權重 0–5 且總和 > 0；
          另有 1/6 的金額是 Ch 16 DEC_TEXT 形狀的十進位字串（最多 5 位小數，會碰到 B2）。
  probe   手寫：B1/B8/B9 的重現輸入與規格邊界。B9 探針只用無害、結果固定的運算式。
用法：python corpus.py > requests.jsonl
"""

import json
import random

CURRENCIES = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}
NAMES = ["alice", "bob", "carol", "dave", "erin", "frank", "grace", "heidi"]


def fmt(minor: int, cur: str) -> str:
    """最小單位整數 → 十進位字串（客戶端送來的樣子）。"""
    exp = CURRENCIES[cur]
    sign = "-" if minor < 0 else ""
    whole, frac = divmod(abs(minor), 10**exp)
    return f"{sign}{whole}.{frac:0{exp}d}" if exp else f"{sign}{whole}"


def normal(rng: random.Random, n: int) -> list[dict]:
    out = []
    for i in range(n):
        cur = rng.choices(list(CURRENCIES), weights=[70, 15, 10, 5])[0]
        major = round(rng.lognormvariate(3.5, 0.8), 2)          # 中位數約 33 元的帳單
        minor = int(major * 10 ** CURRENCIES[cur]) if cur != "JPY" else int(major * 150)
        if rng.random() < 0.05:
            minor = -minor                                        # 退款
        people = rng.sample(NAMES, rng.randint(2, 6))
        weights = {}
        for p in people:
            w = rng.choices(["1", "2", "1/2*2", "3"], weights=[85, 8, 4, 3])[0]
            if rng.random() < 0.03:
                w = rng.choice([f" {w}", f"{w} "])                # 表單沒 trim
            weights[p] = w
        out.append({"src": "normal", "user": f"u{rng.randint(0, 199):03d}",
                    "body": {"amount": fmt(minor, cur), "currency": cur, "weights": weights}})
    return out


def pbt(rng: random.Random, n: int) -> list[dict]:
    out = []
    for i in range(n):
        cur = rng.choice(list(CURRENCIES))
        k = rng.randint(1, 8)
        ws = [rng.randint(0, 5) for _ in range(k)]
        if sum(ws) == 0:
            ws[0] = 1
        if i % 6 == 0:   # Ch 16 DEC_TEXT：-?[0-9]{1,6}(\.[0-9]{0,5})?
            digits = "".join(rng.choice("0123456789") for _ in range(rng.randint(0, 5)))
            amount = f"{rng.choice(['', '-'])}{rng.randint(0, 999999)}" + (f".{digits}" if digits else "")
        else:
            amount = fmt(rng.randint(-10**6, 10**6), cur)
        out.append({"src": "pbt", "user": f"pbt{i:03d}",
                    "body": {"amount": amount, "currency": cur, "weights": {f"p{j}": str(w) for j, w in enumerate(ws)}}})
    return out


PROBES = [
    ("10.01", "USD", {"a": "1", "b": "1", "c": "1"}),            # B1：1001/3
    ("-0.10", "USD", {"a": "1", "b": "1", "c": "1"}),            # B1：負數
    ("0.01", "USD", {"a": "0", "b": "1", "c": "1"}),             # 規格沒說權重 0 拿不拿零頭
    ("12.345", "USD", {"a": "1", "b": "1"}),                     # B2：規格要求拒絕
    ("Infinity", "USD", {"a": "1"}),                             # B8
    ("sNaN", "USD", {"a": "1"}),                                 # B8
    ("5.00", "USD", {"a": "0", "b": "0"}),                       # 權重全 0：規格要求拒絕
    ("1.00", "USD", {"a": "len('abc')", "b": "1"}),              # B9：任意運算式被執行
    ("1.00", "USD", {"a": "__import__('math').floor(2.5)", "b": "1"}),  # B9
    ("1.00", "USD", {"a": "1/49*49", "b": "1"}),                 # eval 的浮點：1/49*49 = 0.999...
]


def main() -> None:
    reqs = normal(random.Random(44), 400) + pbt(random.Random(15), 300)
    reqs += [{"src": "probe", "user": f"probe{i}", "body": {"amount": a, "currency": c, "weights": w}}
             for i, (a, c, w) in enumerate(PROBES)]
    for i, r in enumerate(reqs):
        print(json.dumps({"id": i, **r}, ensure_ascii=False))


if __name__ == "__main__":
    main()
