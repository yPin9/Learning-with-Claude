"""弄壞接班表與決定清單，看檢查器有沒有反應；最後示範一種它看不到的假。"""
import tempfile
from datetime import datetime
from pathlib import Path

import coverage
import review

HERE, DAY = Path(__file__).resolve().parent, datetime(2027, 2, 25)
pos = coverage.read(HERE / "positions.csv")


def table(old=None, new=None):
    rs = coverage.read(HERE / "table_2027.csv")
    if old is None: return rs
    hit = [r for r in rs if (r["position"], r["name"]) == old]
    assert hit, old
    hit[0].update(new)
    return rs


assert coverage.check(pos, table(), DAY) == []
P33, P25 = ("資料庫維運", "P33"), ("帳務隊主管", "P25")
bad = {
    "空表": [], "少一個位子": [r for r in table() if r["position"] != "CTO"],
    "寫已經離職的人": table(P33, {"name": "承恩"}), "寫現任自己": table(P33, {"name": "P31"}),
    "寫不存在的人": table(P33, {"name": "P99"}), "有步數沒有日期": table(P25, {"proof_on": ""}),
    "證據寫在未來": table(P25, {"proof_on": "2027-06-01"}), "步數寫成「快好了」": table(P25, {"step": "快好了"}),
    "沒有下一步": table(P25, {"next": ""}), "先不填，沒寫理由": table(("平台隊主管", "先不填"), {"next": ""}),
}
caught = sum(bool(coverage.check(pos, t, DAY)) for t in bad.values())
print(f"接班表弄壞 {len(bad)} 種，抓到 {caught} 種" + "".join(f"｜沒抓到：{k}" for k, t in bad.items() if not coverage.check(pos, t, DAY)))

src, got = (HERE / "decisions.csv").read_text(encoding="utf-8"), 0
broken = {"沒有資料": src.splitlines()[0] + "\n", "空一格": src.replace(",承恩,事前談", ",,事前談"), "分類寫成「有談」": src.replace("承恩,事前談", "承恩,有談"), "沒寫預測卻說成立": src.replace("宗翰,事後,否,沒寫預測", "宗翰,事後,否,成立")}
for k, text in broken.items():
    assert text != src, k
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "d.csv"; p.write_text(text, encoding="utf-8")
        try: review.load(p); print("沒抓到：", k)
        except ValueError: got += 1
print(f"決定清單弄壞 {len(broken)} 種，抓到 {got} 種")
fake = table(P33, {"step": "4", "proof": "應該可以", "proof_on": "2027-02-01"})
print("把 P33 改成第 4 步、證據寫「應該可以」 →", "通過" if not coverage.check(pos, fake, DAY) else "擋下", "。證據是不是真的，要去問 P33")
raise SystemExit(caught != len(bad) or got != len(broken))
