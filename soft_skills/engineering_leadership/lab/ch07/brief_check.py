"""檢查授權單。用法：uv run python ch07/brief_check.py 檔案.md [...]；0＝通過、1＝有缺、2＝沒給檔案。
只看得到欄位與字面，看不出界線合不合理，也看不出你會不會中途收回去。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.docs import NOBODY, fields

LEVELS = ["告訴我", "建議我", "你決定後告訴我", "你決定"]
NEED = ["要決定的事", "交給誰", "等級", "為什麼", "界線", "權限與資源", "要一起改的預設值", "什麼情況找我", "第一次檢查", "錯了怎麼辦"]


def check(text):
    f = fields(text)
    get = lambda k: f.get(k, "")
    bad = [f"缺「{k}」" for k in NEED if not get(k)]
    if get("交給誰") and (any(w in get("交給誰") for w in NOBODY) or re.search(r"[、和與]", get("交給誰"))):
        bad.append(f"「交給誰」是「{get('交給誰')}」，要是一個人")
    if get("等級") and get("等級").split("（")[0].strip() not in LEVELS:
        bad.append(f"等級「{get('等級')}」不在四級裡：{'／'.join(LEVELS)}")
    if re.search(r"隨時|有問題", get("什麼情況找我")):
        bad.append("「有問題隨時找我」等於沒寫；列出具體情況")
    if re.match(r"(沒有|無)\b|^(沒有|無)$", get("要一起改的預設值")):
        bad.append("預設值寫「沒有」：工具設定、名單、告警對象、會議邀請都查過了嗎？寫出查了哪些")
    if get("第一次檢查") and not re.search(r"\d{4}-\d{2}-\d{2}", get("第一次檢查")):
        bad.append("第一次檢查沒有日期（YYYY-MM-DD）")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法：brief_check.py 檔案.md [...]"); sys.exit(2)
    fail = 0
    for a in sys.argv[1:]:
        bad = check(Path(a).read_text(encoding="utf-8"))
        fail += bool(bad)
        print(f"{'✗' if bad else '✓'} {Path(a).name}" + (f"：{len(bad)} 個問題" if bad else ""))
        for b in bad:
            print("   -", b)
    sys.exit(1 if fail else 0)
