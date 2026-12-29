"""動手前要算的幾個數字。資料與變更通知都是虛構或合成的。
用法（在 lab/ 底下）：uv run python practice-d/whatif.py goal|proxy|tickets
　　　　　　　　　　 uv run python practice-d/whatif.py bl10|map 目錄"""
import csv
import math
import re
import statistics as st
import subprocess
import sys
import tempfile
from pathlib import Path

HERE, LAB = Path(__file__).resolve().parent, Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / "ch21"))
from metrics import A  # noqa: E402

rows = lambda p: list(csv.DictReader(open(p, encoding="utf-8")))


def storymap(backbone, stories, *flags):
    """Ch 22 的 storymap.py 讀固定檔名，所以在暫存目錄擺一份給它。"""
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "ch22").mkdir()
        for name, data in (("backbone", backbone), ("stories", stories)):
            with open(Path(t) / "ch22" / f"{name}.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, data[0].keys())
                w.writeheader()
                w.writerows(data)
        return subprocess.run([sys.executable, LAB / "ch22/storymap.py", *flags], cwd=t, capture_output=True, text=True).stdout


def goal():
    n, ok, hit = len(A), sum(a["ok"] for a in A), sum(a["err"] for a in A)
    clean = sum(a["ok"] and not a["err"] for a in A)
    print(f"[只改善出錯之後] 打開 {n} 次，出過錯 {hit} 次，其中 {ok - clean} 次最後訂到（救回率 {(ok - clean) / hit:.1%}）")
    print("  救回率變成   訂房完成率   無錯完成率")
    for r in (.45, .495, .54, .59, .65):
        print(f"  {r:>8.1%}     {(clean + hit * r) / n:>8.1%}     {clean / n:>8.1%}")
    floor = 1.96 * math.sqrt(2 * ok / n * (1 - ok / n) / n)
    print(f"  完成率要超過 {ok / n + floor:.1%} 才和雜訊分得開；無錯完成率在這條路上不會動")


def proxy():
    r = rows(HERE / "proxy_sample.csv")
    share = [int(x["proxy"]) / int(x["bookings"]) for x in r]
    n, m = sum(int(x["bookings"]) for x in r), st.mean(share)
    print(f"[代訂比例] {n} 筆裡 {m * n:.0f} 筆，{m:.0%}；各家從 {min(share):.0%} 到 {max(share):.0%}")
    a, b = 1.96 * math.sqrt(m * (1 - m) / n), 2.262 * st.stdev(share) / math.sqrt(len(r))  # t(9)
    print(f"  當成 400 筆獨立的預約：95% 區間 {m - a:.0%}～{m + a:.0%}")
    print(f"  當成 10 家租戶        ：95% 區間 {m - b:.0%}～{m + b:.0%}")
    print("[推到全部客戶] 有專職行政的租戶占幾成、其他租戶代訂幾成，都是假設")
    for w in (1, .5, .25):
        print(f"  有專職行政的占 {w:>4.0%}：" + "、".join(f"其他租戶 {o:.0%} → 全體 {w * m + (1 - w) * o:.0%}" for o in (.2, .4)))


def tickets():
    out = subprocess.run([sys.executable, LAB / "ch26/tradeoff.py"], capture_output=True, text=True, check=True).stdout
    pick = re.findall(r"^  (BL-\d\d) .+?｜(\d+) 人日｜\d+ 張", out, re.M)
    names, total = [b for b, _ in pick], sum(int(d) for _, d in pick)
    print(f"[只比客服單的組合] {'、'.join(names)}：{total} 人日")
    print(f"  標案要的 BL-08：{'有' if 'BL-08' in names else '沒有'}；替別人訂的 BL-15：{'有' if 'BL-15' in names else '沒有'}")
    bone = rows(HERE / "starter/3-backbone.csv")
    bone.append(dict(zip(bone[0], ("本人接手", "proxy", "0", "回頭找行政", "N2"))))
    story = [{**s, "release": "1" if s["bl"] in names else "以後"} for s in rows(HERE / "starter/3-stories.csv")]
    print("  全部做完之後，誰還走不完：")
    for m in re.findall(r"✗ (.+)", storymap(bone, story, "--quiet").split("第 2 版")[0]):
        print(f"    {m}")


def bl10(d):
    days = {r["id"]: float(r["days"] or 0) for r in rows(Path(d) / "2-backlog.csv")}
    linked = {b: days[b] for b in ("BL-02", "BL-03", "BL-08", "BL-13") if days[b]}
    s = sum(linked.values())
    print(f"[BL-10 第一批] 這一季真的會做的相關工作：{'、'.join(f'{b} {v:g}' for b, v in linked.items())}，共 {s:g} 人日")
    for cost in (4, 6, 9):
        print(f"  第一批 {cost} 人日：這些工作要便宜 {cost / s:.0%} 才打平")


def show(d):
    story = [{**s, "release": s["release"] or "以後"} for s in rows(Path(d) / "3-stories.csv")]  # 還沒填的先當成以後
    print(storymap(rows(Path(d) / "3-backbone.csv"), story), end="")


if __name__ == "__main__":
    {"goal": goal, "proxy": proxy, "tickets": tickets, "bl10": bl10, "map": show}[sys.argv[1]](*sys.argv[2:])
