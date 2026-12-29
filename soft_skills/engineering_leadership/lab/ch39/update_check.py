"""檢查一串事故更新的節奏與內容。用法：update_check.py 檔案.md　看不到內容是不是真的。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.docs import fields, sections

START, FIRST, EVERY = "06:01", 30, 30  # 第一家客戶反映的時間；第一則與每一則之間的上限（分鐘），是渡口的約定
NEED = ["影響", "已知", "還不知道", "正在做", "客戶現在可以", "下次更新"]
mins = lambda s: int(s[:2]) * 60 + int(s[3:5])


def check(text):
    ups = [(k, fields(v)) for k, v in sections(text).items() if re.match(r"\d\d:\d\d$", k)]
    if not ups:
        return ["一則更新都沒有"]
    bad = []
    if (d := mins(ups[0][0]) - mins(START)) > FIRST:
        bad.append(f"第一則在客戶反映後 {d} 分鐘才發")
    for i, (t, f) in enumerate(ups):
        if miss := [k for k in NEED if not f.get(k)]:
            bad.append(f"{t} 沒有寫：{'、'.join(miss)}")
        body = "".join(f.values())
        if w := re.findall(r"積極|快好了|馬上|敬請見諒|應該沒問題", body):
            bad.append(f"{t} 空話：{'、'.join(w)}")
        if re.search(r"(預計|保證|一定會?)[^，。；]{0,6}(恢復|修好|好)", body):
            bad.append(f"{t} 答應了恢復時間，沒有寫依據")
        if re.match(r"(沒有|無)$", f.get("還不知道", "")):
            bad.append(f"{t} 說沒有不知道的事")
        if i:
            gap = mins(t) - mins(ups[i - 1][0]); said = re.search(r"\d\d:\d\d", ups[i - 1][1].get("下次更新", ""))
            if gap > EVERY:
                bad.append(f"{t} 距離上一則 {gap} 分鐘")
            if said and mins(t) > mins(said[0]):
                bad.append(f"{t} 比答應的 {said[0]} 晚")
    return bad


if __name__ == "__main__":
    fail = 0
    for a in sys.argv[1:] or sys.exit("用法：update_check.py 檔案.md"):
        bad = check(Path(a).read_text(encoding="utf-8")); fail += bool(bad)
        print(("✗ " if bad else "✓ ") + Path(a).name + (f"：{len(bad)} 個問題" if bad else ""))
        for b in bad:
            print("   -", b)
    sys.exit(bool(fail))
