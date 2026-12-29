"""檢查器有沒有牙齒：從通過的計畫開始，一次弄壞一個地方，每一種都要變紅。"""
import copy, sys
from datetime import date
from pathlib import Path
from readiness import AREAS, check, read

rows = read(Path(__file__).parent / "plans/final.csv"); day = date(2027, 2, 23)
if check(rows, day): sys.exit("原稿就不過，測不了")
def edit(k, **kw): r = copy.deepcopy(rows); r[k].update(kw); return r
must = next(i for i, r in enumerate(rows) if r["must"] == "是"); done = next(i for i, r in enumerate(rows) if r["done"] == "是")
cases = {f"拿掉「{a}」": [r for r in rows if r["area"] != a] for a in AREAS}
cases |= {"負責人空白": edit(must, owner=""), "負責人寫部門": edit(must, owner="行銷團隊"), "日期寫「盡快」": edit(must, due="盡快"), "排在上市之後": edit(must, due="2027-03-01"), "完成但沒證據": edit(done, proof=""), "空的檔案": []}
miss = [k for k, r in cases.items() if not check(r, day)]
print(f"[弄壞 {len(cases)} 種] 變紅 {len(cases) - len(miss)} 種" + (f"；沒抓到：{miss}" if miss else "")); sys.exit(1 if miss else 0)
