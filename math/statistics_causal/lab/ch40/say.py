"""檢查一段要給決策者看的文字。用法：say.py 檔案…（不給檔案就檢查 ch40/mail/ 全部）
看得到：缺區間、缺分母、只有相對、把顯著當重要、缺打平點、信心詞沒有數字、誤讀 95%、沒有建議、沒有前提、小數太多。
看不到：數字是不是真的、對象有沒有被換掉。結束碼：0 通過、1 有問題、2 沒檢查到。"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent / "mail"
NUM = r"[-+−]?\d[\d,]*(?:\.\d+)?"
RANGE = rf"{NUM}\s*(?:%|個百分點|次|萬|元)?\s*(?:～|到)\s*{NUM}|±|正負"
VAGUE = r"很有機會|很可能|可能|大概|應該會|幾乎確定|不確定性"
RULES = {
    "缺區間": lambda t: not re.search(RANGE, t),
    "缺分母": lambda t: not re.search(r"每 ?[\d,]+ ?(?:次|人|單|位)", t),
    "只有相對": lambda t: bool(re.search(rf"(?:增|減|提升|成長|下降)\S{{0,6}}? ?{NUM}%", t)) and not re.search(r"個百分點|每 ?[\d,]+ ?(?:次|人|單|位)", t),
    "把顯著當重要": lambda t: "顯著" in t and "打平" not in t,
    "缺打平點": lambda t: "打平" not in t,
    "信心詞沒有數字": lambda t: any(re.search(VAGUE, s) and not re.search(r"\d", s) for s in re.split(r"[。；！\n]", t)),
    "誤讀 95%": lambda t: bool(re.search(r"95% ?的(?:機率|機會|使用者|人)", t)),
    "沒有建議": lambda t: not re.search(r"建議(?!持續觀察)|請你決定", t),
    "沒有前提": lambda t: not re.search(r"沒有算進|前提|照舊", t),
    "小數太多": lambda t: bool(re.search(r"\d\.\d{3,}", t)),
}


def check(text):
    return [name for name, bad in RULES.items() if bad(text)]


if __name__ == "__main__":
    files = [Path(a) for a in sys.argv[1:]] or sorted(HERE.glob("*.md"))
    bad = 0
    for f in files:
        text = f.read_text(encoding="utf-8").strip() if f.exists() else ""
        if not text: print(f"？ {f.name}：沒有內容，沒檢查到"); sys.exit(2)
        found = check(text); bad += bool(found)
        print(f"{'✗' if found else '✓'} {f.name}：{'、'.join(found) or '沒抓到問題'}")
    if not files: print("沒有檔案"); sys.exit(2)
    sys.exit(bool(bad))
