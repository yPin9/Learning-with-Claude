"""用「那一天看得到的資料」算一個數字。
用法：measure.py 2026-02-13                          印出常用的數字
      measure.py 等審查 2026-02-02 2026-02-14 2026-02-13   項目、起、迄（不含）、哪一天看的
資料只看到那天傍晚 6 點半；還沒有人看的變更不會算進等審查，所以剛改規則時會低估。
"""
import sys
from datetime import datetime, timedelta
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import between, hours, rows
from ellab.stats import median

TEAM, CHENGEN, ZONGHAN = "派車隊", "P04", "P05"
day = lambda s: datetime.strptime(s.strip(), "%Y-%m-%d")
mine = cache(lambda name: [x for x in rows(name) if x["team"] == TEAM])


def prs(a, b, now):
    """那段時間送出的變更，分成已經有人看的和還沒有人看的。"""
    sent = between(mine("prs"), "opened", a, min(b, now))
    return [p for p in sent if p["first_review"] < now], [p for p in sent if p["first_review"] >= now]


def wait(who=lambda r: True):
    return lambda a, b, now: median(hours(p["opened"], p["first_review"]) for p in prs(a, b, now)[0] if who(p["reviewer"]))


def share(pid):
    return lambda a, b, now: sum(p["reviewer"] == pid for p in prs(a, b, now)[0]) / len(prs(a, b, now)[0])


def weeks(a, b, now):
    return hours(a, min(b, now)) / 168


def failed(a, b, now):
    d = between(mine("deploys"), "deployed", a, min(b, now))
    return f"{sum(x['failed'] for x in d)}/{len(d)}"


def interrupts(a, b, now):
    done = between(mine("work_items"), "finished", a, min(b, now))
    return sum(x["type"] == "插單" for x in done) / len(done)


def survey(q):
    def mean(a, b, now):
        name = f"{a.year}Q{(a.month + 2) // 3}"
        got = [x[q] for x in mine("survey") if x["quarter"] == name]
        if b > now or len(got) < 5: raise ValueError(f"{name} 的問卷那天還沒有，或不到 5 份")
        return sum(got) / len(got)
    return mean


def calendar(kind):
    return lambda a, b, now: sum(hours(x["start"], x["end"]) for x in rows("calendar") if x["category"] == kind and a <= day(x["week"]) < min(b, now))


# 名稱：(算法, 單位, 容許誤差)
MEASURES = {
    "等審查": (wait(), "小時", .5), "承恩審的等": (wait(lambda r: r == CHENGEN), "小時", .5), "別人審的等": (wait(lambda r: r != CHENGEN), "小時", .5),
    "承恩審占比": (share(CHENGEN), "%", .01), "宗翰審占比": (share(ZONGHAN), "%", .01),
    "承恩每週審": (lambda a, b, n: sum(p["reviewer"] == CHENGEN for p in prs(a, b, n)[0]) / weeks(a, b, n), "個", .2),
    "每週送出": (lambda a, b, n: sum(map(len, prs(a, b, n))) / weeks(a, b, n), "個", .2),
    "承恩看過": (lambda a, b, n: sum(p["reviewer"] == CHENGEN for p in between(mine("prs"), "first_review", a, min(b, n))), "個", 0),
    "還沒人看": (lambda a, b, n: len(prs(a, b, n)[1]), "個", 0), "部署失敗": (failed, "次", 0), "插單占比": (interrupts, "%", .01),
    **{f"問卷q{i}": (survey(f"q{i}"), "分", .06) for i in range(1, 9)},
    "行事曆寫程式": (calendar("寫程式"), "小時", .1), "行事曆一對一": (calendar("一對一"), "小時", .1),
}


@cache
def value(name, a, b, seen):
    """seen 那天傍晚 6 點半看得到的數字。迄日在 seen 之後的隔天以上，視為偷看未來。"""
    if name not in MEASURES: raise ValueError(f"沒有「{name}」這個項目；可用：{'、'.join(MEASURES)}")
    if b > seen + timedelta(days=1): raise ValueError(f"迄日 {b:%Y-%m-%d} 超過看資料的那天")
    if a >= b: raise ValueError("起日要早於迄日")
    v = MEASURES[name][0](a, b, seen + timedelta(hours=18, minutes=30))
    return v


def show(name, v):
    unit = MEASURES[name][1]
    return v + " " + unit if isinstance(v, str) else f"{v:.0%}" if unit == "%" else f"{v:.0f} {unit}" if isinstance(v, int) else f"{v:.1f} {unit}"


def pad(s, n):
    return s + " " * max(0, n - sum(1 + (ord(c) > 255) for c in s))


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if len(a) == 4:
            print(f"{a[0]}：{show(a[0], value(a[0], *map(day, a[1:])))}（{a[1]} 起，{a[2]} 前；{a[3]} 傍晚看）")
        elif len(a) == 1:
            seen = day(a[0]); spans = [(day("2025-07-01"), day("2026-01-05")), (day("2026-01-05"), day("2026-02-02")), (day("2026-02-02"), seen + timedelta(days=1))]
            if seen < day("2026-02-03"): raise ValueError("規則是 2026-02-02 才訂的，請給之後的日期")
            print(f"[{a[0]} 傍晚 6 點半看得到的] " + pad("接手前半年", 14) + pad("接手四週", 14) + "規則之後")
            for n in ["等審查", "承恩審的等", "別人審的等", "還沒人看", "承恩審占比", "宗翰審占比", "承恩每週審", "每週送出", "部署失敗", "插單占比"]:
                print("  " + pad(n, 28) + "".join(pad(show(n, value(n, x, y, seen)), 14) for x, y in spans).rstrip())
        else:
            sys.exit(__doc__)
    except (ValueError, IndexError, ZeroDivisionError) as e:
        print("算不出來：", e or "這段時間沒有資料"); sys.exit(2)
