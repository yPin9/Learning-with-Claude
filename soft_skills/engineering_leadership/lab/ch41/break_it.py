"""弄壞輸入要報錯；再示範一種看不到的情況。"""
import tempfile
from pathlib import Path
from week import HERE, gaps, load

src = (HERE / "weeks.csv").read_text(encoding="utf-8")
row = "你 2027-01,見客戶與對外,0\n"
assert row in src
bad = {"漏填一項": src.replace(row, ""), "職責打錯字": src.replace(row, row.replace("見客戶", "見顧客")), "同一項寫兩次": src + row, "一週 140 小時": src.replace("你 2027-01,帶主管,7", "你 2027-01,帶主管,99")}


def run(text):
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "w.csv"; p.write_text(text, encoding="utf-8")
        return load(p)


caught = 0
for name, t in bad.items():
    try: run(t); print("  沒抓到：", name)
    except ValueError: caught += 1
print(f"弄壞 {len(bad)} 種，抓到 {caught} 種")
fake = src.replace(row, row.replace(",0", ",1")).replace("你 2027-01,和執行長一起經營公司,2.5", "你 2027-01,和執行長一起經營公司,4").replace("你 2027-01,親手寫程式與審查,5.5", "你 2027-01,親手寫程式與審查,1")
d, w = run(fake)
print("把三格的時數填到剛好過關 → 不合", sum(map(len, gaps(d, w["你 2027-01"], 100))), "處。時間花了，事情有沒有做好，它不知道")
raise SystemExit(caught != len(bad))
