"""承諾單檢查。用法：promise_check.py 檔案.md …；0＝通過、1＝有缺、2＝沒給檔案。
看得到格子有沒有填、日期前後對不對；看不到客戶原話是不是真的。"""
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.docs import NOBODY, fields

NEED = ["客戶原話", "日期後面的事", "說到哪一級", "開工日", "五成與八成", "給客戶的日期", "先給哪一塊", "拿掉什麼", "決定的人", "問過的人", "誰去說", "做不到的話"]
LEVEL = ["提過", "會做", "日期", "合約"]


def days(s):
    out = []
    for m in re.findall(r"20\d\d-\d\d-\d\d", s or ""):
        try:
            out.append(date.fromisoformat(m))
        except ValueError:
            pass
    return out


def check(text):
    f = fields(text)
    if not f:
        return ["沒有讀到任何欄位"]
    bad = [f"缺「{k}」" for k in NEED if not f.get(k)]
    g = lambda k: f.get(k, "")
    if g("客戶原話") and "「" not in g("客戶原話"):
        bad.append("客戶原話沒有引號：這是誰的轉述？")
    if g("日期後面的事") and not days(g("日期後面的事")):
        bad.append("日期後面的事沒有寫是哪一天")
    if g("說到哪一級") and not any(g("說到哪一級").startswith(x) for x in LEVEL):
        bad.append(f"說到哪一級：請用 {'／'.join(LEVEL)} 開頭")
    est, told, start = days(g("五成與八成")), days(g("給客戶的日期")), days(g("開工日"))
    if g("五成與八成") and len(est) != 2:
        bad.append("五成與八成要各一個日期")
    elif est and est[0] >= est[1]:
        bad.append("八成的日期要比五成晚")
    if g("給客戶的日期") and not told:
        bad.append("給客戶的日期不是日期")
    if start and est and est[0] <= start[0]:
        bad.append("五成的日期早於開工日")
    if len(est) == 2 and told and told[-1] < est[1] and "例外" not in g("給客戶的日期"):
        bad.append("給客戶的日期早於八成那天，沒有寫例外理由")
    if re.match(r"(沒有|無|不用|都要)", g("拿掉什麼")):
        bad.append("拿掉什麼：答應新的事，沒有任何東西往後，通常是還沒想")
    if any(w in g("決定的人") for w in NOBODY) or re.search(r"[、；和]", g("決定的人")):
        bad.append("決定的人要是一個人")
    if g("問過的人") and not re.search(r"主管|宗翰|文傑|詩涵|家豪|志偉", g("問過的人")):
        bad.append("問過的人裡沒有要做這件事的那一隊")
    b = days(g("做不到的話"))
    if g("做不到的話") and not b:
        bad.append("做不到的話：沒有寫最晚哪天說")
    elif b and told and b[0] >= told[-1]:
        bad.append("通知日不早於給客戶的日期，等於當天才說")
    if g("做不到的話") and "備案" not in g("做不到的話"):
        bad.append("做不到的話：沒有備案")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法：promise_check.py 檔案.md …"); sys.exit(2)
    fail = 0
    for p in map(Path, sys.argv[1:]):
        bad = check(p.read_text(encoding="utf-8")); fail += bool(bad)
        print(f"{'✗' if bad else '✓'} {p.name}" + (f"：{len(bad)} 個問題" if bad else ""))
        for b in bad:
            print("   -", b)
    sys.exit(1 if fail else 0)
