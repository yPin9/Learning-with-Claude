"""文件與對話的檢查。規則只看得到字面：能擋下缺欄位，擋不下寫得漂亮的空話。"""
import re
from pathlib import Path

VAGUE = ["盡快", "儘快", "適時", "持續優化", "大幅", "顯著", "全面提升", "強化", "賦能", "世界級", "業界領先", "最佳實踐", "高品質", "積極"]
NOBODY = ["大家", "團隊", "全體", "相關人員", "工程部", "所有人"]


def sections(text):
    """把 markdown 依 ## 切開，回傳 {標題: 內容}。"""
    out, cur = {}, None
    for line in text.splitlines():
        if m := re.match(r"^##\s+(.+?)\s*$", line):
            cur = m[1]; out[cur] = ""
        elif cur is not None:
            out[cur] += line + "\n"
    return out


def fields(text):
    """讀「- 欄位：內容」。同名欄位後面的蓋掉前面的。"""
    return {m[1].strip(): m[2].strip() for m in re.finditer(r"^- ([^：\n]{1,20})：(.*)$", text, re.M)}


def vague(text):
    return [w for w in VAGUE if w in text]


def turns(path_or_text):
    """逐字稿：每行「名字：內容」。回傳 [(名字, 內容)]；# 和 > 開頭的是說明，不算發言。"""
    text = Path(path_or_text).read_text(encoding="utf-8") if isinstance(path_or_text, Path) else path_or_text
    out = [(m[1], m[2]) for m in re.finditer(r"^(?![#>\-])([^\s：]{1,6})：(.+)$", text, re.M)]
    if not out:
        raise ValueError("沒有讀到任何一句發言")
    return out


def talk_share(ts):
    """每個人的字數占比（去掉標點）。"""
    n = {}
    for who, s in ts:
        n[who] = n.get(who, 0) + len(re.sub(r"[\W_]", "", s))
    total = sum(n.values())
    return {k: v / total for k, v in n.items()}


def questions(ts, who):
    """把某個人的問句分成開放式與封閉式。只看字面，會誤判。"""
    q = [s for w, t in ts if w == who for s in re.findall(r"[^。？！]*？", t)]
    openers = r"什麼|怎麼|哪|為什麼|多久|幾|誰|如何"
    return [s for s in q if re.search(openers, s)], [s for s in q if not re.search(openers, s)]
