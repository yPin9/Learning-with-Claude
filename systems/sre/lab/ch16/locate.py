"""六層真的服務串成一條，藏一個故障，用對半切找出是哪一層。

uv run python -m ch16.locate                 三個示範，附每一步的理由
uv run python -m ch16.locate --quiz 7        出一題：只給症狀與指標，自己判斷
uv run python -m ch16.locate --quiz 7 --answer
"""
import random
import sys
import time
from contextlib import contextmanager

from ch02.text import pad
from srelab import metrics
from srelab.svc import get, service

LAYERS = ("候位室", "入口", "訂單", "座位", "連線池", "資料庫")      # 為了練習對半切，比開演的圖多拆了幾層
KINDS = {"error": "回錯誤", "slow": "變慢", "down": "停掉了", "link": "連不到下一層"}
SLOW = 0.3                                                          # 超過這個秒數算慢；正常約 0.05 秒


@contextmanager
def chain(where=None, kind=None):
    """最深的一層先開。where 是第幾層，kind 是 KINDS 的一種。"""
    up, url = [], None
    try:
        for i in reversed(range(len(LAYERS))):
            target = "http://127.0.0.1:9" if (i, kind) == (where, "link") else url        # 9 號 port 沒有人在聽
            s = service(LAYERS[i], workers=8, work_ms=5, down=[target] if target else (), down_timeout=3).start()
            up.append(s)
            url = s.url
        up.reverse()
        if kind == "error":
            up[where].fault["error"] = 1.0
        elif kind == "slow":
            up[where].fault["extra_ms"] = 600.0
        elif kind == "down":
            up[where].stop()
        yield up
    finally:
        for i, s in enumerate(up):
            if (i, kind) != (where, "down"):
                s.stop()


def probe(s):
    """直接問這一層（它會繼續往下問）。回傳 '好' 或壞的樣子。"""
    t = time.perf_counter()
    code, _ = get(s.url, timeout=4)
    if code == 0:
        return "沒有回應"
    if code != 200:
        return f"回 {code}"
    return "慢" if time.perf_counter() - t > SLOW else "好"


def bisect(up, say=print):
    """lo 以上已知是壞的，hi 起已知是好的。每次問中間那層：壞，問題在它或更深；好，問題在它上面。"""
    lo, hi, asked = 0, len(up), 0
    first = probe(up[0])
    say(f"    先確認症狀：從{LAYERS[0]}進去，{first}")
    if first == "好":
        return None, 1
    while hi - lo > 1:
        mid, asked = (lo + hi) // 2, asked + 1
        got = probe(up[mid])
        say(f"    直接問{LAYERS[mid]}：{got} → 問題在" + (f"{LAYERS[mid]}或更深" if got != "好" else f"{LAYERS[mid]}的上面"))
        lo, hi = (lo, mid) if got == "好" else (mid, hi)
    return lo, asked


def verdict(up, i):
    """停在第 i 層：它自己壞，還是它和下一層之間的連線壞？"""
    below = up[i + 1] if i + 1 < len(up) else None
    here = probe(up[i])
    if here == "沒有回應":
        return f"{LAYERS[i]}停掉了"
    if here == "回 502" and below and probe(below) == "好":
        return f"{LAYERS[i]}說下游失敗，可是直接問{LAYERS[i + 1]}是好的 → 查兩層之間的連線與設定"
    return f"{LAYERS[i]}自己{'變慢' if here == '慢' else '回錯誤'}"


def counts(s):
    """這一層自己的指標：(收到, 失敗, 花超過 0.25 秒的)。抓不到回 None。"""
    code, body = get(s.url + "/metrics", timeout=1)
    if code != 200:
        return None
    m = metrics.parse(body)
    by = {dict(k)["code"]: v for (n, k), v in m.items() if n == "http_requests_total"}
    fast = sum(v for (n, k), v in m.items() if n == "http_request_duration_seconds_bucket" and dict(k)["le"] == "0.25")
    total = sum(by.values())
    return int(total), int(total - by.get("200", 0)), int(total - fast)


def quiz(seed, answer):
    rng = random.Random(seed)
    where, kind = rng.randrange(len(LAYERS)), rng.choice(list(KINDS))
    if kind == "link" and where == len(LAYERS) - 1:
        where -= 1                                                  # 最後一層沒有下一層
    with chain(where, kind) as up:
        for _ in range(5):
            get(up[0].url, timeout=4)
        print(f"[第 {seed} 題] 從候位室送了 5 筆。每一層自己的指標：")
        print("  " + pad("", 8) + "".join(pad(h, 8, True) for h in ("收到", "失敗", "很慢")))
        for name, s in zip(LAYERS, up):
            c = counts(s)
            print("  " + pad(name, 8) + ("".join(pad(str(x), 8, True) for x in c) if c else "   沒有資料"))
        if answer:
            print(f"  答案：{LAYERS[where]}{KINDS[kind]}")
        else:
            print("  哪一層？哪一種（回錯誤、變慢、停掉了、連不到下一層）？想好再加 --answer")


def main():
    for title, where, kind in (("訂單大量失敗", 4, "error"), ("使用者說很慢，沒有錯誤", 3, "slow"), ("又是大量失敗", 2, "link")):
        print(f"[{title}]")
        with chain(where, kind) as up:
            i, asked = bisect(up)
            print(f"    問了 {asked} 層 → {verdict(up, i)}")


if __name__ == "__main__":
    a = sys.argv[1:]
    quiz(int(a[a.index("--quiz") + 1]), "--answer" in a) if "--quiz" in a else main()
