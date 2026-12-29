"""把錯誤預算政策寫成程式：先檢查它能不能執行，再用二月逐日重放。

評估時間是每天 00:00，只用前一天為止的資料；大型開賣在第一小時結束時另外結算。
用法：python -m ch06.policy [政策檔.json]
"""
import json
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from ch02.text import pad
from srelab import slo, traffic as T
from srelab.data import rows

HERE = Path(__file__).resolve().parent
DAY = 1440
TESTS = {                                             # 變更紀錄裡查得到的條件，才寫得成規則
    "reviewed": lambda c: c["reviewed"] == "yes",
    "canary": lambda c: c["canary"] == "yes",
    "nothing": lambda c: False,                       # 什麼都不放行，除了 never_block
}


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def is_date(s):
    try:
        return bool(datetime.strptime(str(s), "%Y-%m-%d"))
    except ValueError:
        return False


def problems(p):
    """列出這份政策為什麼沒辦法執行。空清單才算可以。"""
    out = []
    if not is_date(p.get("review_on")):
        out.append("沒有下次檢視日期")
    if not p.get("escalate_to"):
        out.append("意見不合時要找誰，沒有寫")
    if len(p.get("approvers", {})) < 2:
        out.append("只有一方同意：至少要有產品和工程")
    if p.get("no_events") != "keep" or p.get("no_data") not in [v.get("name") for v in p.get("levels", [])]:
        out.append("沒有事件、沒有資料的那天怎麼算，沒有寫")
    if not p.get("never_block"):
        out.append("沒有例外清單：照字面，連退版和安全修補都會被擋")
    if not p.get("objectives"):
        out.append("沒有任何目標")
    if not p.get("levels"):
        out.append("沒有任何一級")
    for v in p.get("levels", []):
        n = v.get("name", "（沒有名字）")
        if isinstance(v.get("used"), bool) or not isinstance(v.get("used"), (int, float)):
            out.append(f"「{n}」的觸發條件不是數字：{v.get('used')!r}")
        if not v.get("owner") or v["owner"] in ("全體", "大家", "團隊"):
            out.append(f"「{n}」沒有指名負責人：{v.get('owner')!r}")
        for r in v.get("require", []) or ["（空白）"]:
            if r not in TESTS:
                out.append(f"「{n}」的限制無法判斷：{r!r}")
        if not v.get("do") or not v.get("exit"):
            out.append(f"「{n}」沒有寫要做什麼，或怎樣才算結束")
    return out


def daily(ob, missing=()):
    """每天的 (total, bad)；missing 是抓不到資料的日子，回 None。"""
    total, bad = T.load(ob["id"])
    skip = set()
    if ob.get("skip_onsale_hour"):
        for stamp, _, _ in T.ONSALES:
            skip |= set(range(T.minute(stamp), T.minute(stamp) + 60))
    out = []
    for d in range(28):
        ms = [m for m in range(d * DAY, (d + 1) * DAY) if m not in skip]
        out.append(None if d in missing else (sum(total[m] for m in ms), sum(bad[m] for m in ms)))
    return out


def grade(p, ob, days):
    """[(用掉的比例或 None, 等級, 說明)]，第 i 筆是第 i 天結束時的結論，隔天零點生效。"""
    out, level = [], "正常"
    for i, today in enumerate(days):
        win = [d for d in days[max(0, i + 1 - p["window_days"]):i + 1] if d]
        n, b = sum(d[0] for d in win), sum(d[1] for d in win)
        if today is None:
            out.append((None, p["no_data"], "沒有資料"))
            continue                                  # level 不變：資料回來後從原本的等級接著算
        if n == 0:
            out.append((None, level, "還沒有任何事件"))
            continue
        u = slo.used(n, b, ob["target"])
        level = next((v["name"] for v in reversed(p["levels"]) if u >= v["used"]), "正常")
        out.append((u, level, ""))
    return out


def onsale_misses(p):
    """第一小時沒達到目標的開賣：[(結算時間, SLI)]。"""
    o, out = p.get("onsale"), []
    if not o:
        return out
    total, bad = T.load("checkout")
    for stamp, _, _ in T.ONSALES:
        a = T.minute(stamp)
        s = slo.sli(sum(total[a:a + 60]), sum(bad[a:a + 60]))
        if s < o["target"]:
            out.append((T.when(a + 60), s))
    return out


def blocked(p, missing=()):
    """回傳 [(變更, 哪條規則, 等級)]。以二月的變更紀錄重放。"""
    require = {v["name"]: v["require"] for v in p["levels"]}
    stops = onsale_misses(p)
    out = []
    grades = {ob["id"]: grade(p, ob, daily(ob, missing)) for ob in p["objectives"]}
    for c in rows("changes"):
        t = datetime.strptime(c["time"], "%Y-%m-%d %H:%M")
        if not T.START <= t < T.START + timedelta(days=28):
            continue
        hit = None
        for ob in p["objectives"]:
            i = (t - T.START).days - 1                # 昨天結束時的等級，今天生效
            if c["service"] in ob["services"] and i >= 0:
                lv = grades[ob["id"]][i][1]
                if lv != "正常" and not all(TESTS[r](c) for r in require[lv]):
                    hit = (c, ob["name"], lv)
        for since, _ in stops:                        # 二月底前沒有完成條件的紀錄，所以一路停到月底
            if t >= since and c["service"] in p["onsale"]["services"]:
                hit = (c, p["onsale"]["name"], p["onsale"]["level"])
        if hit:
            out.append(hit)
    return out


def replay(p, missing=()):
    for ob in p["objectives"]:
        print(f"  {ob['name']}　目標 {ob['target']:.1%}")
        last = None
        for i, (u, lv, why) in enumerate(grade(p, ob, daily(ob, missing))):
            if (lv, why) != last:
                d = T.START + timedelta(days=i)
                print(f"    {d.month}/{d.day:<3}" + pad("用掉 " + ("  —" if u is None else f"{u:4.0%}"), 12) + f"→ {lv}" + (f"（{why}）" if why else ""))
            last = (lv, why)
        print(f"    2/28 " + pad("用掉 " + ("  —" if u is None else f"{u:4.0%}"), 12) + f"→ {lv}")
    for t, s in onsale_misses(p):
        print(f"  {p['onsale']['name']}　目標 {p['onsale']['target']:.0%}\n    {t:%-m/%-d %H:%M} 結算 {s:.1%} → {p['onsale']['level']}，直到完成條件達成")


def main(path):
    p = read(path)
    bad = problems(p)
    if bad:
        print(f"[{p.get('title', path)}] 無法執行，{len(bad)} 個地方要改")
        for x in bad:
            print("  - " + x)
        return 1
    print(f"[{p['title']}] 可以執行。二月逐日重放，只列等級改變的日子")
    replay(p)
    hits = blocked(p)
    feb = [c for c in rows("changes") if c["time"][:7] == "2027-02"]
    print(f"[二月的 {len(feb)} 筆變更] 會被擋 {len(hits)} 筆")
    for (rule, lv), n in Counter((r, lv) for _, r, lv in hits).items():
        ids = [c["id"] for c, r, l in hits if (r, l) == (rule, lv)]
        print(f"  {rule}／{lv}：{n} 筆（{ids[0]}{'～' + ids[-1] if n > 1 else ''}）")
    print("  變更紀錄沒有「用途」欄位，分不出其中哪些屬於例外清單")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else HERE / "policy.json"))
