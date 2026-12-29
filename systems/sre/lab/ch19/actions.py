"""39 項行動項：做完多少、哪一種做得完、同類事故回來時還有哪幾項沒做。

uv run python -m ch19.actions            以 3 月 1 日的資料計算
uv run python -m ch19.actions 2027-04-01 換一個日期
"""
import sys
from datetime import date
from statistics import median

from ch02.text import pad
from srelab.data import rows

KIND = {"prevent": "防止", "detect": "偵測", "mitigate": "止血", "process": "提醒／規定"}
# 強度是人工標的：就算每個人都忘了這件事，它還有沒有用？
STRONG = {
    "改設計": "A-01 A-04 A-06 A-11 A-14 A-20 A-29 A-30 A-31 A-32 A-33 A-37 A-38 A-39",
    "自動檢查": "A-02 A-07 A-10 A-12 A-13 A-15 A-16 A-18 A-21 A-22 A-24 A-26 A-28 A-35",
    "流程": "A-05 A-08 A-17 A-19 A-23 A-25 A-27 A-34 A-36",
    "提醒大家": "A-03 A-09",
}
# 同類事故也是人工標的：同一個弱點，不一定是同一個觸發因素
FAMILY = {
    "開賣時容量不足": "INC-07 INC-13 INC-25",
    "設定改了就全部生效": "INC-08 INC-12 INC-15 INC-21",
    "付安變慢或中斷": "INC-03 INC-19",
    "東西到期或用完": "INC-01 INC-06",
}


def days(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def table(acts, groups, today):
    for name, mine in groups:
        done = [a for a in mine if a["closed"]]
        late = [days(a["due"], today) for a in mine if not a["closed"] and a["due"] < today]
        took = f"{median(days(a['opened'], a['closed']) for a in done):4.0f} 天" if done else "   —"
        print("  " + pad(name, 12) + f"{len(done):2}／{len(mine):2}　{len(done) / len(mine):4.0%}　做完的中位數 {took}　"
              + (f"過期 {len(late)} 項，最久 {max(late)} 天" if late else "沒有過期"))


def main(argv):
    today = argv[0] if argv else "2027-03-01"
    date.fromisoformat(today)
    acts, inc = rows("actions"), {r["id"]: r for r in rows("incidents")}
    marked = " ".join(STRONG.values()).split()
    assert sorted(marked) == sorted(a["id"] for a in acts), "每一項都要標強度，而且只標一次"
    left = [a for a in acts if not a["closed"]]
    late = [a for a in left if a["due"] < today]
    print(f"[總數] {len(acts)} 項，做完 {len(acts) - len(left)}，未完成 {len(left)}，其中過期 {len(late)}（{today}）")
    print("[照種類]")
    table(acts, [(v, [a for a in acts if a["kind"] == k]) for k, v in KIND.items()], today)
    print("[照強度] 強的在上面")
    table(acts, [(k, [a for a in acts if a["id"] in v.split()]) for k, v in STRONG.items()], today)
    print("[同類事故又來了] 那一刻，前幾次留下的行動項")
    for name, ids in FAMILY.items():
        ids = ids.split()
        print(f"  {name}")
        for i, this in enumerate(ids[1:], 1):
            t = inc[this]["start"][:10]
            old = [a for a in acts if a["incident"] in ids[:i] and a["opened"] <= t]
            undone = [a for a in old if not a["closed"] or a["closed"] > t]
            print(f"    {this} {t}　{len(old)} 項裡 {len(undone)} 項沒做："
                  + ("、".join(f"{a['id']} {a['action']}" + (f"（過期 {days(a['due'], t)} 天）" if a["due"] < t else "（還沒到期）")
                              for a in undone) or "全部做完了"))
    conf = [r for r in rows("changes") if r["kind"] == "config"]
    ok = sum(r["reviewed"] == "yes" for r in conf)
    print(f"[標成完成，有在發生嗎] A-17「設定變更要兩人確認」2026-06-13 完成；{conf[0]['time'][:10]} 之後的設定變更 "
          f"{len(conf)} 筆，有第二個人看過的 {ok} 筆（{ok / len(conf):.0%}）")


if __name__ == "__main__":
    main(sys.argv[1:])
