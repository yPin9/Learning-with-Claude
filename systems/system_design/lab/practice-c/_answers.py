"""寫完再看。每條隱藏規則各有一個「拿掉它」的版本；拿掉之後輸出有變，才算那條規則真的被用到。"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path[:0] = [".", "practice-c"]
import feed
import legacy
from sdlab.stats import table

SRC = Path("practice-c/legacy.py").read_text(encoding="utf-8")
RULES = {   # 代號: (物流商, 規則, [(原本, 拿掉之後)])
    "END": ("企鵝冷鏈", "沒有檔尾，整份不收", [('if not lines or not lines[-1].startswith("#END"): return []', 'if not lines: return []\n    if not lines[-1].startswith("#END"): lines = [*lines, "#END"]')]),
    "WIDE": ("企鵝冷鏈", "單號的全形字轉半形", [('unicodedata.normalize("NFKC", no)', "no")]),
    "TEST": ("企鵝冷鏈", "TEST 開頭的不收", [('if no.startswith("TEST"): continue', "pass")]),
    "PGX": ("企鵝冷鏈", "PGX 開頭的不收", [('if no.startswith("PGX"): continue', "pass")]),
    "24H": ("企鵝冷鏈", "24 點算隔天 0 點", [('late = hm.startswith("24")', "late = False")]),
    "ZONE": ("企鵝冷鏈", "不看時區欄，一律當台灣時間", [("no, code, ts, _, note", "no, code, ts, zone, note"), ("timedelta(days=late)", 'timedelta(days=late, hours=8 * (zone == "+00"))')]),
    "CASE": ("企鵝冷鏈", "狀態碼不分大小寫", [("code = code.upper()", "pass")]),
    "ELSE": ("企鵝冷鏈", "不認得的狀態碼當成已收件", [('"R1": "returned"}.get(code, "picked_up")', '"R1": "returned"}.get(code, "unknown")')]),
    "NOTE": ("企鵝冷鏈", "已送達但備註拒收，算退回", [('if code == "D9" and note == "拒收": st = "returned"', "pass")]),
    "LAST": ("企鵝冷鏈", "同檔同單號同狀態碼，後面的蓋前面的", [("keep[no, code] =", "keep[no, code, len(keep)] =")]),
    "NEG": ("企鵝冷鏈", "負的代收改成 0", [("max(int(cod), 0)", "int(cod)")]),
    "SKIP": ("企鵝冷鏈", "讀不懂的列安靜丟掉", [("except ValueError:\n            pass", 'except ValueError:\n            keep[ln, ""] = (ln, "?", "", 0)')]),
    "TICK": ("灰雁速遞", "同一秒的第二筆加一秒", [('if at <= last.get(r["no"], datetime.min):', "if False:")]),
    "BACK": ("石虎快遞", "寄件人簽收的配達，算退回", [('if st == "delivered" and r.get("by") == "寄件人"', "if False")]),
    "PIECE": ("藍鯨貨運", "多件只看第一件", [('if not piece.startswith("1/"): continue', "pass")]),
    "DAY": ("山羌物流", "只有日期的，補 23:59", [('ts += " 23:59"', 'ts += " 00:00"')]),
    "VOID": ("水獺店到店", "取消的不收", [('if code == "90": continue', "pass")])}


def without(rule):
    src = SRC
    for a, b in RULES[rule][2]:
        assert src.count(a) == 1, f"{rule} 找不到要拿掉的地方：{a}"
        src = src.replace(a, b)
    env = {"__name__": f"legacy_{rule}"}; exec(compile(src, f"legacy without {rule}", "exec"), env); return env["run"]


ALL = {k: without(k) for k in RULES}


def hits(carrier, lines):
    """這幾列資料用到哪幾條規則。"""
    base = legacy.run(carrier, "x", lines)
    return {k for k, run in ALL.items() if RULES[k][0] == carrier and run(carrier, "x", lines) != base}


def wrap(*rows, end=True): return [feed.HEAD, *rows, *([f"#END,{len(rows)}"] if end else [])]


def hidden():
    """檢查用的檔案：每條規則一份最小的，加上兩兩碰在一起的，加上二十個怪事放大十倍的夜晚。"""
    t = "2026-10-05 14:20"
    out = {"H01": wrap(f"PG1,D9,{t},+08,,0", f"PG2,D9,{t},+08,,0", end=False), "H02": wrap(f"PG１２,D9,{t},+08,,0"), "H03": wrap(f"TEST9,D9,{t},+08,,0", f"PG3,D9,{t},+08,,0"),
           "H04": wrap(f"PGX4,D9,{t},+08,,0", f"PG4,D9,{t},+08,,0"), "H05": wrap("PG5,D9,2026-12-31 24:10,+08,,0"), "H06": wrap(f"PG6,D9,{t},+00,,0"),
           "H07": wrap(f"PG7,d9,{t},+08,,0"), "H08": wrap(f"PG8,H2,{t},+08,,0", f"PG8,ZZ,{t},+08,,0"), "H09": wrap(f"PG9,D9,{t},+08,拒收,480"),
           "H10": wrap(f"PG10,T1,{t},+08,,0", "PG10,T1,2026-10-05 13:00,+08,,0"), "H11": wrap(f"PG11,D9,{t},+08,,-480"), "H12": wrap("PG12,D9", f"PG13,D9,{t},+08,,0"),
           "H13": wrap(f"PG１４,d9,2026-02-28 24:05,+00,拒收,-1", f"PG14,D9,2026-03-01 01:00,+00,,0"), "H14": wrap(f"PG15,T1,{t},+08,拒收,0", f"PG15,r1,{t},+08,拒收,0"),
           "H15": wrap(), "H16": []}
    rnd = random.Random(77)
    for k in range(20): out[f"H{17 + k}"] = feed.night(date(2026, 12, 1) + timedelta(days=k), rnd, odd=10)
    return out


def main():
    h = feed.history(); names = list(h); rows = []
    for k, (c, text, _) in RULES.items():
        if c != "企鵝冷鏈": continue
        used = [n for n in names if ALL[k](c, n, h[n]) != legacy.run(c, n, h[n])]
        rows.append((text, len([n for n in used if n in names[-14:]]), len(used), "只有讀程式才知道" if not used else "14 天影子看不到" if not set(used) & set(names[-14:]) else ""))
    print("[企鵝的規則，各在幾個晚上用到]"); table(rows, ["規則", "最近 14 晚", "全部 120 晚", ""], right=(1, 2))


if __name__ == "__main__": main()
