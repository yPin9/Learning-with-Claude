"""第 6 關的「線上流量」：固定 seed 產生請求，一行一個 JSON（每次相同）。

這是我們假設的流量分布，不是真實流量——shadow 只看得到流量裡有的東西（例如這裡沒有 10^28 等級的金額）。
  single  70%：單一幣別的帳（舊版也會算）；prefs 空白或全是 base
  multi   25%：支出用 2–3 種幣別、有人選別的結算幣別（新功能；舊版回 400）
  invalid  5%：缺匯率、匯率 0、prefs 寫了不存在的幣別（新舊版都該回 400）
用法：python corpus.py [--n 400] [--seed 7] > requests.jsonl
"""

import argparse
import json
import random

EXP = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}
# 以 USD 計的匯率（1 單位 X = ? USD）；其他 base 的匯率由它換算，取 6 位有效數字（像報價系統給的樣子）
USD_PER = {"USD": 1.0, "EUR": 1.08, "JPY": 0.0067, "KWD": 3.25}
NAMES = ["alice", "bob", "carol", "dave", "erin", "frank"]


def rates_for(base: str) -> dict[str, str]:
    return {c: f"{USD_PER[c] / USD_PER[base]:.6g}" for c in EXP if c != base}


def amount(rnd: random.Random, cur: str) -> str:
    usd = rnd.choice([rnd.uniform(3, 60), rnd.uniform(20, 400)])  # 一杯咖啡到一頓聚餐
    major = usd / USD_PER[cur]
    exp = EXP[cur]
    return f"{major:.{exp}f}"


def expense(rnd: random.Random, people: list[str], cur: str) -> str:
    who = rnd.sample(people, rnd.randint(1, len(people)))
    parts = [f"{n}*2" if rnd.random() < 0.15 else n for n in who]
    return f"{rnd.choice(people)} paid {amount(rnd, cur)} {cur} for {','.join(parts)}"


def request(rnd: random.Random, i: int) -> dict:
    kind = rnd.choices(["single", "multi", "invalid"], [70, 25, 5])[0]
    base = rnd.choices(["USD", "EUR", "JPY"], [5, 3, 2])[0]
    people = rnd.sample(NAMES, rnd.randint(2, 5))
    rates = rates_for(base)
    if kind == "single":
        exps = [expense(rnd, people, base) for _ in range(rnd.randint(1, 5))]
        prefs = {n: base for n in people if rnd.random() < 0.2}
    else:
        curs = [base] + rnd.sample([c for c in EXP if c != base], rnd.randint(1, 2))
        exps = [expense(rnd, people, rnd.choice(curs)) for _ in range(rnd.randint(2, 5))]
        prefs = {n: rnd.choice(list(EXP)) for n in people if rnd.random() < 0.5}
        if kind == "invalid":
            broken = rnd.choice(["missing", "zero", "pref"])
            if broken == "pref":
                prefs[people[0]] = "XXX"
            else:
                victim = next(c for c in curs if c != base)
                if broken == "missing":
                    del rates[victim]
                else:
                    rates[victim] = "0"
    return {"id": f"r{i:04d}", "user": f"u{rnd.randint(0, 199):03d}", "kind": kind,
            "body": {"base": base, "rates": rates, "prefs": prefs, "expenses": exps}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    for i in range(a.n):
        print(json.dumps(request(rnd, i), ensure_ascii=False))


if __name__ == "__main__":
    main()
