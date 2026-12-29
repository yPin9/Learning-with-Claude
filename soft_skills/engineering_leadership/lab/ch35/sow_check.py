"""委外工作說明檢查：五件一定要寫的事，加上看起來像在管別人員工的字眼。
只看字面，不能判斷法律關係；通過之後仍要給法務看。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.docs import fields

NEED = ["要做的事", "怎麼驗收", "成果歸屬", "帳號與資料", "換人與交接", "結束時", "合作方式", "計價", "我們的窗口"]
DATE = r"20\d\d-\d\d-\d\d"
CONTROL = {"由你們排工作": r"分配工作|指派工作", "由你們准假": r"請假(要|須|需)|准假", "排進你們的班表": r"值班|排班|輪班",
           "每天到班": r"每天進|每日進|打卡|簽到", "挑人或面試": r"面試|指定.{0,4}人選", "照工時付錢": r"每月 ?\d|每人月|按時計"}
RULES = [("要做的事", r"不含|不包括", "沒有寫不含什麼，範圍會一直長"),
         ("要做的事", r"^(?!.*依需求).*$", "「依需求調整」等於沒有範圍"),
         ("怎麼驗收", DATE, "沒有日期"),
         ("怎麼驗收", r"P\d\d|客戶", "沒有寫由誰、用什麼動作驗收"),
         ("怎麼驗收", r"不過|做不到|未通過", "沒有寫不通過怎麼辦"),
         ("成果歸屬", r"著作財產權歸", "沒有約定著作財產權歸誰"),
         ("成果歸屬", r"倉庫", "沒有寫程式碼放在誰的倉庫"),
         ("帳號與資料", r"個人資料|個資", "沒有寫會不會碰到個人資料"),
         ("帳號與資料", r"停用|收回", "沒有寫帳號哪天收回"),
         ("帳號與資料", r"轉包|複委託", "沒有寫能不能再轉包"),
         ("換人與交接", r"\d+ ?(天|週|個工作天)", "沒有寫換人時的交接天數"),
         ("結束時", r"不自動續約", "會自動續約，或沒有寫"),
         ("結束時", r"P\d\d.*獨自|獨自.*P\d\d", "沒有安排自己的人獨自改一次"),
         ("我們的窗口", r"P\d\d", "窗口沒有寫到人"),
         ("我們的窗口", r"\d+ ?人日", "沒有編自己人的時間")]


def check(text):
    f = fields(text)
    if not f:
        return ["沒有讀到任何欄位"]
    bad = [f"缺「{k}」" for k in NEED if not f.get(k)]
    bad += [f"「{k}」{msg}" for k, pat, msg in RULES if f.get(k) and not re.search(pat, f[k])]
    how = f.get("合作方式", "") + f.get("計價", "") + f.get("換人與交接", "")
    bad += [f"像在管自己的員工：{name}（找法務與慧敏）" for name, pat in CONTROL.items() if re.search(pat, how)]
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("用法：sow_check.py 檔案.md …")
    fail = 0
    for p in map(Path, sys.argv[1:]):
        bad = check(p.read_text(encoding="utf-8")); fail += bool(bad)
        print(f"{'✗' if bad else '✓'} {p.name}" + (f"：{len(bad)} 個問題" if bad else ""))
        for b in bad:
            print(f"   - {b}")
    sys.exit(1 if fail else 0)
