"""把好的那一份逐一弄壞，確認檢查器會變紅；再示範一種它看不到的壞。"""
import sys
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
import announce_check
import plan_check

good = lambda: plan_check.load(HERE / "plan_v1.csv")
row = lambda rows, who: next(r for r in rows if r["who"] == who)


def drop(who):
    return [r for r in good() if r["who"] != who]


def shift(who, **kw):
    rows = good(); r = row(rows, who); r["when"] += timedelta(**kw); return rows


def how(who, x):
    rows = good(); row(rows, who)["how"] = x; return rows


cases = {"漏掉 P39": drop("P39"), "漏掉慧敏": drop("慧敏"), "家豪從公告才知道": drop("家豪"), "沒有公告那一列": drop("全工程"),
         "P31 只收到一封信": how("P31", "書面"), "志偉前一天才知道": shift("志偉", days=7), "P37 比四位主管還晚": shift("P37", hours=4),
         "先告訴 P32，一週後才公布": shift("P32", days=-7), "改到星期五下午": shift("全工程", days=3), "公布改到 17:00": shift("全工程", hours=2)}
miss = 0
for name, rows in cases.items():
    bad = plan_check.check(rows); miss += not bad
    print(("✓ 抓到　" if bad else "✗ 沒抓到　") + name)
text = (HERE / "announce_v1.md").read_text(encoding="utf-8")
n = 0
for k in announce_check.NEED:
    n += bool(announce_check.check("\n".join(l for l in text.splitlines() if not l.startswith(f"- {k}："))))
print(f"公告拿掉任何一欄：{n}/{len(announce_check.NEED)} 會變紅")
lie = text.replace("這是志偉的決定，我同意", "這是志偉的決定")
print("看不到的壞：志偉其實沒有同意，公告照樣寫「這是志偉的決定」→ " + ("沒抓到" if not announce_check.check(lie) else "抓到"))
sys.exit(bool(miss) or n < len(announce_check.NEED))
