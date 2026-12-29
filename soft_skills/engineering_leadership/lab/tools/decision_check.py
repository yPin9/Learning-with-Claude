"""檢查決策紀錄缺了什麼。用法：uv run python tools/decision_check.py 檔案.md [...]

0＝都通過、1＝有缺、2＝沒給檔案。它查得到欄位有沒有寫、有沒有日期與機率，
查不出理由對不對、證據是不是真的。
"""
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.docs import NOBODY, fields, vague

NEED = ["決定", "日期", "決定的人", "訊號", "還不知道", "沒選的", "回得了頭嗎", "預測", "什麼會讓我改變主意", "回看日", "誰承擔後果"]


def day(s):
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s or "")
    try:
        return date(*map(int, m.groups())) if m else None
    except ValueError:
        return None


def check(text):
    f = fields(text)
    bad = [f"缺「{k}」" for k in NEED if not f.get(k)]
    get = lambda k: f.get(k, "")
    if get("決定的人") and any(w in get("決定的人") for w in NOBODY):
        bad.append(f"決定的人是「{get('決定的人')}」，要是一個人")
    if get("訊號") and len(re.findall(r"[；;]", get("訊號"))) < 1:
        bad.append("訊號只有一條來源；至少兩條，用「；」分開")
    if get("訊號") and not re.search(r"\d", get("訊號")):
        bad.append("訊號裡沒有任何數字或日期")
    if get("預測") and not re.search(r"\d{1,3}\s?%", get("預測")):
        bad.append("預測沒有寫機率（例如 70%），之後無法檢討")
    made, back = day(get("日期")), day(get("回看日"))
    if get("日期") and not made:
        bad.append("日期不是 YYYY-MM-DD")
    if get("回看日") and not back:
        bad.append("回看日不是 YYYY-MM-DD")
    if made and back and back <= made:
        bad.append("回看日要在決定之後")
    if get("回得了頭嗎") and not re.match(r"(可以|很難|不行)", get("回得了頭嗎")):
        bad.append("回得了頭嗎：請用「可以／很難／不行」開頭，再寫代價")
    if w := vague(get("決定")):
        bad.append(f"決定裡有空話：{'、'.join(w)}")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法：decision_check.py 檔案.md [...]"); sys.exit(2)
    fail = 0
    for a in sys.argv[1:]:
        bad = check(Path(a).read_text(encoding="utf-8"))
        fail += bool(bad)
        print(f"{'✗' if bad else '✓'} {Path(a).name}" + (f"：{len(bad)} 個問題" if bad else ""))
        for b in bad:
            print("   -", b)
    sys.exit(1 if fail else 0)
