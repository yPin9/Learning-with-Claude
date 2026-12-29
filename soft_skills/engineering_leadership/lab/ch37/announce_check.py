"""檢查一份組織變動公告。查得到有沒有說出代價、日期與未知；查不出說的是不是真的。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.docs import fields, vague

NEED = ["什麼會變", "什麼不會變", "為什麼", "沒選的做法", "誰會比較辛苦", "還不知道", "哪天開始", "什麼時候回來看", "怎樣算沒用", "有問題找誰"]
FOG = ["組織效能", "更敏捷", "更緊密", "下一階段", "陸續公布", "全力支持", "因應", "轉任新的角色"]


def check(text):
    f = fields(text); g = lambda k: f.get(k, "")
    bad = [f"沒有寫「{k}」" for k in NEED if not g(k)]
    if g("什麼不會變") and not all(w in g("什麼不會變") for w in ("薪資", "值班")):
        bad.append("「什麼不會變」沒有提到薪資和值班，那是大家第一個想問的")
    if re.match(r"(沒有|無|不會)", g("誰會比較辛苦")):
        bad.append("「誰會比較辛苦」寫沒有。一定有")
    if re.match(r"(沒有|無)", g("還不知道")):
        bad.append("「還不知道」寫沒有。大家會自己猜")
    for k in ("哪天開始", "什麼時候回來看"):
        if g(k) and not re.search(r"20\d\d-\d\d-\d\d", g(k)):
            bad.append(f"「{k}」沒有日期")
    if g("怎樣算沒用") and not re.search(r"\d|[兩三四五六]", g("怎樣算沒用")):
        bad.append("「怎樣算沒用」沒有數字或日期")
    words = [w for w in FOG if w in text] + vague(text)
    return bad + ([f"空話 {len(words)} 個：{'、'.join(words)}"] if words else [])


if __name__ == "__main__":
    fail = 0
    for a in sys.argv[1:] or sys.exit("用法：announce_check.py 檔案.md"):
        bad = check(Path(a).read_text(encoding="utf-8")); fail += bool(bad)
        print(("✗ " if bad else "✓ ") + Path(a).name + (f"：{len(bad)} 個問題" if bad else ""))
        for b in bad:
            print("   -", b)
    sys.exit(bool(fail))
