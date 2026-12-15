"""產生一批固定 seed 的「重放流量」：python traffic.py > traffic.jsonl

每行 {"id", "scenario", "path", "body"}。scenario 只是產生時的意圖（例如 b2-excess-decimals），
不是標準答案；某個請求有沒有真的觸發 bug，由 spec_oracle.py 事後判定。
"""

import json
import random

SEED = 45
N = 600
NAMES = ["ann", "ben", "cai", "dee", "eli", "fay", "gus", "hal"]
EXP = {"USD": 2, "JPY": 0, "KWD": 3}


def amount(rng, cur, negative=False):
    e = EXP[cur]
    minor = rng.randint(1, 50_000 * 10**e // 100 if e else 50_000)
    s = f"{minor // 10**e}.{minor % 10**e:0{e}d}" if e else str(minor)
    return "-" + s if negative else s


def split(rng, scenario):
    cur = rng.choices(["USD", "JPY", "KWD"], [7, 2, 1])[0]
    n = rng.randint(2, 6)
    names = rng.sample(NAMES, n)
    amt = amount(rng, cur, negative=(scenario == "refund"))
    if scenario in ("equal", "refund"):
        weights = ["1"] * n
    elif scenario == "weighted":
        weights = [str(rng.randint(1, 3)) for _ in range(n)]
    elif scenario == "expr":                      # API 文件允許的算式寫法，"2/2" 與 "1" 是同一個權重
        weights = ["1"] * n
        weights[rng.randrange(n)] = rng.choice(["2/2", "1/2*2", "3-2"])
    elif scenario == "b2-excess-decimals":
        cur = "USD"
        amt = f"{rng.randint(1, 500)}.{rng.randint(0, 99):02d}{rng.randint(1, 9)}"
        weights = ["1"] * n
    elif scenario == "b8-special":
        amt = rng.choice(["Infinity", "-Infinity", "sNaN", "NaN"])
        weights = ["1"] * n
    elif scenario == "zero-weights":
        weights = ["0"] * n
    elif scenario == "b9-injection":              # 會被 eval 執行的權重；只讀 os.name 的長度，無副作用
        weights = ["1"] * n
        weights[0] = "len(__import__('os').name)"
    return {"amount": amt, "currency": cur, "weights": dict(zip(names, weights))}


def settle(rng, scenario):
    n = rng.randint(2, 6) if scenario == "random" else rng.choice([4, 6])
    names = rng.sample(NAMES, n)
    if scenario == "random":
        vals = [rng.randint(-20_000, 20_000) for _ in range(n - 1)]
        vals.append(-sum(vals))
    else:                                         # 成對的債務：一個人欠的剛好等於另一個人該收的
        vals = []
        for _ in range(n // 2):
            x = rng.randint(1, 20_000)
            vals += [x, -x]
    return {"balances": dict(zip(names, vals))}


MIX = [  # (路徑, scenario, 權重)
    ("/split", "equal", 38), ("/split", "weighted", 14), ("/split", "refund", 4), ("/split", "expr", 4),
    ("/split", "b2-excess-decimals", 3), ("/split", "b8-special", 1), ("/split", "zero-weights", 1),
    ("/settle", "random", 25), ("/settle", "paired", 10),
]


def main() -> None:
    rng = random.Random(SEED)
    rows = []
    for i in range(N):
        path, scenario, _ = rng.choices(MIX, [m[2] for m in MIX])[0]
        body = split(rng, scenario) if path == "/split" else settle(rng, scenario)
        rows.append({"id": f"r{i:04d}", "scenario": scenario, "path": path, "body": body})
    # 一筆注入（B9），放在固定位置，不靠亂數
    rows[300] = {"id": "r0300", "scenario": "b9-injection", "path": "/split", "body": split(rng, "b9-injection")}
    # 一筆 sNaN（B8 的另一種例外），同樣放在固定位置
    body = split(rng, "b8-special")
    body["amount"] = "sNaN"
    rows[450] = {"id": "r0450", "scenario": "b8-special", "path": "/split", "body": body}
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
