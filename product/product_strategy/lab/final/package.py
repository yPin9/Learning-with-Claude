"""把六份文件讀成資料。讀不懂的地方丟 ValueError 並說是哪一份，不要默默略過。"""
import re
from datetime import date
from pathlib import Path
from world import WEEK, commits, items

FILES = ["1-diagnosis.md", "2-segment.md", "3-pricing.md", "4-portfolio.md", "5-finance.md", "6-board.md"]
ID = r"(?:RM-\d\d[ab]?|X\d)"; DAY = r"\d{4}-\d\d-\d\d"
CASES = ["照舊", "甲反應小", "甲反應中", "甲反應大"]


class Package:
    def __init__(self, folder):
        self.dir = Path(folder); self.text = {f: (self.dir / f).read_text(encoding="utf-8") if (self.dir / f).is_file() else "" for f in FILES}
        self.sec = {}
        for f, t in self.text.items():
            part = re.split(r"^## (.+)$", t, flags=re.M); self.sec[f] = {k.strip(): b for k, b in zip(part[1::2], part[2::2])}

    def rows(self, n, section):
        """第 n 份的某一段：[(冒號前, 冒號後), ...]，空的不算。"""
        out = []
        for ln in self.sec[FILES[n - 1]].get(section, "").splitlines():
            m = re.match(r"- ([^：]+)：\s*(\S.*)", ln)
            if m: out.append((m[1].strip(), m[2].strip()))
        return out

    def get(self, n, section, key):
        return " ".join(v for k, v in self.rows(n, section) if k == key)

    def ids(self, section, letter):
        """第一份的前提或放棄：{P1: 整行}。"""
        out = {}
        for k, v in self.rows(1, section):
            m = re.match(rf"({letter}\d+)\b", k)
            if not m: raise ValueError(f"1-diagnosis.md｜{section}：「{k[:12]}」前面要有編號，例如 {letter}1")
            if m[1] in out: raise ValueError(f"1-diagnosis.md｜{section}：{m[1]} 寫了兩次")
            out[m[1]] = f"{k}：{v}"
        return out

    def bets(self):
        """{B2: (萬, 人週, 現金, 整行)}；保留款沒有人週，全部是現金。"""
        out = {}
        for k, v in self.rows(4, "組合"):
            if k == "合計": continue
            m = re.match(r"(\d+) 萬(?:；(\d+) 人週；現金 (\d+) 萬)?", v)
            if not re.fullmatch(r"B\d|保留款", k) or not m or (k != "保留款" and m[2] is None): raise ValueError(f"4-portfolio.md｜組合：「{k}」讀不懂（格式：B2：190 萬；18 人週；現金 66 萬；…）")
            out[k] = (int(m[1]), int(m[2] or 0), int(m[3] or m[1]), v)
        return out

    def total(self):
        m = re.match(r"(\d+) 萬；(\d+) 人週；現金 (\d+) 萬", self.get(4, "組合", "合計"))
        if not m: raise ValueError("4-portfolio.md｜組合：「合計」要寫成 400 萬；20 人週；現金 262 萬")
        return tuple(int(x) for x in m.groups())

    def work(self):
        """本季項目：[(編號, 中估, 整行)]、自訂項目 {X1: (低, 中, 高)}。"""
        order, extra = [], {}
        for k, v in self.rows(4, "本季項目"):
            i = re.match(ID, k); m = re.match(r"(\d+)/(\d+)/(\d+) 人週", v); n = re.match(r"(\d+) 人週", v)
            if not i or (i[0][0] == "X") != bool(m) or not (m or n): raise ValueError(f"4-portfolio.md｜本季項目：「{k}」讀不懂（格式：RM-03：6 人週；… 或 X1 名稱：4/6/10 人週；假設…）")
            if i[0] in [o[0] for o in order]: raise ValueError(f"4-portfolio.md｜本季項目：{i[0]} 寫了兩次")
            if m:
                extra[i[0]] = tuple(float(x) for x in m.groups())
                if not 0 < extra[i[0]][0] < extra[i[0]][1] < extra[i[0]][2]: raise ValueError(f"4-portfolio.md｜本季項目：{i[0]} 的低、中、高要一個比一個大")
            elif i[0] not in items(): raise ValueError(f"4-portfolio.md｜本季項目：沒有 {i[0]}")
            order.append((i[0], float((m or n)[2 if m else 1]), f"{k}：{v}"))
        return order, extra

    def move(self):
        m = re.search(rf"徵才 (\d) 位，({DAY}) 起", self.get(4, "產能", "調人")); return (int(m[1]), date.fromisoformat(m[2])) if m else None

    def ways(self):
        out = {}
        for k, v in self.rows(4, "承諾"):
            m = re.match(rf"(履行|換|改期|買斷|婉拒)([^；]*)；\s*(交付|回覆) ({DAY})(.*)", v)
            if k not in commits() or not m: raise ValueError(f"4-portfolio.md｜承諾：「{k}：{v[:16]}…」讀不懂（格式：C-01：換 RM-01a；交付 2027-02-26；把握 90%；…）")
            if k in out: raise ValueError(f"4-portfolio.md｜承諾：{k} 寫了兩次")
            sure = re.search(r"把握 (\d+)%", v); ids = re.findall(ID, m[2]) or (commits()[k]["need"] if m[1] in ("履行", "改期") else [])
            have = [o[0] for o in self.work()[0]]; ids = [j for i in ids for j in (("RM-01a", "RM-01b") if i == "RM-01" and "RM-01" not in have else (i,))]
            out[k] = dict(way=m[1], ids=ids, kind=m[3], day=date.fromisoformat(m[4]), sure=int(sure[1]) if sure else None, text=v, later="下一季" in v)
        return out

    def cut(self):
        """對甲的價格：不跟 → None；連鎖降 20%，2027-03 起 → (區隔, 幾成, 月)。"""
        v = self.get(3, "對甲的回應", "價格")
        if v.startswith("不跟"): return None
        m = re.match(r"(單店|多店|連鎖|診所|全部)降 (\d+)%，2027-(\d\d) 起", v)
        if not m or not 0 < int(m[2]) <= 100 or not 1 <= int(m[3]) <= 12: raise ValueError("3-pricing.md｜對甲的回應：「價格」要寫「不跟…」或「連鎖降 20%，2027-03 起」；免費就是降 100%")
        return m[1], int(m[2]) / 100, int(m[3])

    def levers(self):
        return tuple((k, int(m)) for k, m in re.findall(r"(遇缺不補|廣告減三成) 2027-(\d\d)", self.get(5, "現金", "對策")))

    def stops(self):
        out = {}
        for k, v in self.rows(5, "停損"):
            m = re.match(rf"(T\d+) ({DAY})$", k); w = re.match(r"看 ([P\d、]+)；\s*如果(.+?)→(.+?)；\s*([^；]+)決定", v)
            if not m or not w: raise ValueError(f"5-finance.md｜停損：「{k}」讀不懂（格式：T1 2027-01-29：看 P1；如果 …（有數字）→ …；若寧決定）")
            out[m[1]] = dict(day=date.fromisoformat(m[2]), see=re.findall(r"P\d+", w[1]), cond=w[2].strip(), act=w[3].strip(), who=w[4].strip())
        return out


def money(wan, weeks): return wan - weeks * WEEK
