"""合成檔案。history() 是企鵝最近 120 晚的檔案，拿來重播；samples() 是其他五家各一小份。同一個種子永遠一樣。"""
import json
import random
import sys
from datetime import date, datetime, timedelta

HEAD = "單號,狀態碼,時間,時區,備註,代收"
LAST = date(2026, 12, 22)
WIDE = str.maketrans("0123456789", "０１２３４５６７８９")


def night(day, rnd, rows=60, odd=1.0):
    """一晚的檔案。odd 放大怪事出現的機會。"""
    out, base = [], datetime(day.year, day.month, day.day, 21) - timedelta(days=1)
    for _ in range(rows):
        no, at = f"PG{rnd.randrange(10**8):08d}", base + timedelta(minutes=rnd.randrange(1_440))
        code, zone, note, cod = rnd.choice(["P1", "H1", "T1", "D1", "D9", "D9", "R1"]), "+08", "", rnd.choice([0, 0, 0, 480, 1280])
        ts = at.strftime("%Y-%m-%d %H:%M")
        hit = lambda p: rnd.random() < p * odd
        if hit(.03): zone = "+00"
        if hit(.003): code = code.lower()
        if hit(.002): no = no[:2] + no[2:].translate(WIDE)
        if at.hour == 0 and hit(.03): ts = f"{at - timedelta(days=1):%Y-%m-%d} 24:{at:%M}"
        if day >= date(2026, 12, 1) and hit(.008): code = "H2"
        if code == "D9" and hit(.015): note = "拒收"
        out.append(f"{no},{code},{ts},{zone},{note},{cod}")
        if hit(.002): out.append(f"{no},{code},{(at + timedelta(minutes=7)):%Y-%m-%d %H:%M},{zone},{note},{cod}")
        if hit(.0006): out.append(f"{no},{code},{ts}")
        if hit(.0006): out.append(f"TEST{rnd.randrange(1000):03d},D9,{ts},+08,,0")
    return [HEAD, *out, f"#END,{len(out)}"]


def history(days=120, seed=2026):
    rnd, out = random.Random(seed), {}
    for k in range(days):
        day = LAST - timedelta(days=days - 1 - k); name, lines = f"PG_{day:%Y%m%d}", night(day, rnd)
        if day == date(2026, 11, 12): out[f"{name}.csv"], name = lines[:31], f"{name}_2"        # 傳到一半斷線，稍後重傳整份
        out[f"{name}.csv"] = lines
    return out


def samples():
    j = lambda **k: json.dumps(k, ensure_ascii=False)
    return {"灰雁速遞": [j(no="GG1", ev="created", at="2026-12-20 09:00:00"), j(no="GG1", ev="hub", at="2026-12-20 09:00:00"), j(no="GG2", ev="done", at="2026-12-20 10:00:00")],
            "石虎快遞": [j(no="TG1", st="外出配送", ts="2026-12-20T01:00:00Z", by="司機"), j(no="TG1", st="配達", ts="2026-12-20T03:00:00Z", by="收件人"), j(no="TG2", st="配達", ts="2026-12-20T03:10:00Z", by="寄件人")],
            "藍鯨貨運": ["WH1-1/3;到;202612201100", "WH1-2/3;到;202612201105", "WH1-3/3;轉;202612200900", "WH2-1/1;配;202612200800"],
            "山羌物流": ["SQ1|配送中|2026/12/20 14:20", "SQ1|已送達|2026/12/20", "SQ2|已收件|2026/12/20 08:00"],
            "水獺店到店": ["OT1,10,1766200000", "OT1,90,1766203600", "OT2,30,1766200000", "OT2,70,1766290000"]}


if __name__ == "__main__":
    h = history()
    if len(sys.argv) > 1: print("\n".join(h.get(sys.argv[1]) or sys.exit(f"沒有這個檔：{sys.argv[1]}")))
    else:
        names = list(h); print(f"企鵝冷鏈：{len(h)} 個檔案，{names[0]} 到 {names[-1]}，共 {sum(len(v) - 1 - v[-1].startswith('#END') for v in h.values()):,} 列資料")
        for c, lines in samples().items(): print(f"{c}：{len(lines)} 列，例如 {lines[0]}")
