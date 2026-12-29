"""檢查 Markdown 交付物（ADR、設計文件、計畫）。沒有檢查到任何東西時算失敗。"""
import re
import sys


def sections(text):
    """{標題: 內文}，標題不含 #；程式碼區塊裡的 # 不算標題。"""
    out, cur, fence = {}, None, False
    for line in text.splitlines():
        if line.lstrip().startswith("```"): fence = not fence
        m = None if fence else re.match(r"#{1,6}\s+(.*)", line)
        if m: cur = m[1].strip(); out[cur] = ""
        elif cur is not None: out[cur] += line + "\n"
    return {k: v.strip() for k, v in out.items()}


def tables(text):
    """每張表變成 [{欄名: 值}]。"""
    out, block = [], []
    for line in text.splitlines() + [""]:
        if line.strip().startswith("|"): block.append([c.strip() for c in line.strip().strip("|").split("|")]); continue
        if len(block) >= 3: out.append([dict(zip(block[0], r)) for r in block[2:]])
        block = []
    return out


class Report:
    def __init__(self, name): self.name, self.checked, self.bad = name, 0, []

    def need(self, ok, message):
        self.checked += 1
        if not ok: self.bad.append(message)
        return ok

    def finish(self):
        """印結果並回傳結束碼：0 通過、1 有問題、2 什麼都沒檢查。"""
        if not self.checked: print(f"ERROR {self.name}：沒有檢查到任何項目"); return 2
        for b in self.bad: print(f"  ✗ {b}")
        print(f"{'FAIL' if self.bad else 'PASS'} {self.name}：{self.checked} 項檢查，{len(self.bad)} 項沒過")
        return 1 if self.bad else 0


def run(check):
    """命令列外殼：check(path) -> Report。沒給檔案也算失敗。"""
    if len(sys.argv) < 2: sys.exit("用法：給至少一個檔案")
    sys.exit(max(check(p).finish() for p in sys.argv[1:]))
