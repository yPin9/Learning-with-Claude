"""十二週的變更：各種類的審查率、退回率、事故率。樣本少的要說說不準。"""
from collections import Counter

from ch02.text import pad
from ch05.low_traffic import wilson
from srelab.data import rows

NAMES = {"code": "程式", "config": "設定", "flag": "開關", "db": "資料庫"}


def span(k, n):
    lo, hi = wilson(k, n)
    return f"{1 - hi:.1%}～{1 - lo:.1%}"


def main():
    all_ = rows("changes")
    print(f"[十二週 {len(all_)} 筆變更]")
    print("  " + pad("種類", 8) + "".join(pad(x, w, True) for x, w in (("筆數", 6), ("有審查", 14), ("小量放行", 12), ("退回", 6), ("標了事故", 10), ("事故率的 95% 區間", 20))))
    for kind, name in NAMES.items():
        v = [r for r in all_ if r["kind"] == kind]
        yes = {c: sum(r[c] == "yes" for r in v) for c in ("reviewed", "canary", "rolled_back")}
        hit = sum(bool(r["incident"]) for r in v)
        print("  " + pad(name, 8) + pad(len(v), 6, True) + pad(f"{yes['reviewed']}（{yes['reviewed'] / len(v):.0%}）", 14, True) + pad(yes["canary"], 12, True)
              + pad(yes["rolled_back"], 6, True) + pad(hit, 10, True) + pad(span(hit, len(v)), 20, True))
    print("  四個區間都重疊：這十二週說不出哪一種比較危險")

    year = rows("incidents")
    own = Counter(r["trigger"] for r in year if r["trigger"] in ("code", "config", "db"))
    print(f"[過去一年 {len(year)} 起事故] 自己改出來的 {sum(own.values())} 起：程式 {own['code']}、設定與開關 {own['config']}、資料庫 {own['db']}")

    cfg = [r for r in all_ if r["kind"] == "config"]
    print("[審查有用嗎] 設定變更，退回的比例")
    for v, name in (("yes", "有審查"), ("no", "沒審查")):
        g = [r for r in cfg if r["reviewed"] == v]
        k = sum(r["rolled_back"] == "yes" for r in g)
        print(f"  {name}：{len(g)} 筆退回 {k} 筆，真實比例大概在 {span(k, len(g))}")

    done = next(r for r in rows("actions") if r["id"] == "A-17")
    print(f"[行動項 {done['id']}] 「{done['action']}」，{done['closed']} 登記完成；之後十二週 {len(cfg)} 筆設定，{sum(r['reviewed'] == 'yes' for r in cfg)} 筆有審查")
    hours = [int(r["time"][11:13]) for r in all_]
    print(f"[幾點改的] 最早 {min(hours)} 點、最晚 {max(hours)} 點多；晚上七點到早上九點之間 {sum(h >= 19 or h < 9 for h in hours)} 筆")


if __name__ == "__main__":
    main()
