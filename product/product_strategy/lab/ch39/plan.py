"""檢查四月那張打算：塞不塞得下、拿掉的事有沒有人接。上限是我訂的，不是標準。"""
import sys
from week import mine, read

LIMIT = 45


def check(name):
    w, old = read(name), read("2026-10"); m = mine(w); bad = []
    if m.hours.sum() > LIMIT: bad.append(f"你要 {m.hours.sum():.0f} 小時，超過 {LIMIT}；其中項目與回答占 {m.hours[m.unit.isin(['項目', '回答'])].sum():.0f}")
    if (m.unit == "").any(): bad.append("有分不出產出的時段")
    if not (m.unit == "選擇").any(): bad.append("沒有留時間做選擇")
    gone = old[old.unit == "項目"].hours.sum() - w[w.unit == "項目"].hours.sum()
    if gone > 5: bad.append(f"原本每週 {old[old.unit == '項目'].hours.sum():.0f} 小時的項目工作，有 {gone:.0f} 小時不見了，沒有寫誰接")
    if w.who.str.strip().eq("").any(): bad.append("有事情沒有寫誰做")
    return bad, m.hours.sum(), w[w.who != "你"].groupby("who").hours.sum().to_dict()


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit("用法：plan.py 檔名 ...")
    fail = 0
    for n in sys.argv[1:]:
        bad, h, others = check(n); fail += bool(bad); print(f"[{n}] 你 {h:.0f} 小時" + "".join(f"，{k} {v:.0f} 小時" for k, v in others.items()) + ("：不通過" if bad else "：通過")); print("".join(f"  - {b}\n" for b in bad), end="")
    sys.exit(bool(fail))
