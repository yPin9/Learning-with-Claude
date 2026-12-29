"""把參考解答複製到暫存目錄，每次只弄壞一處，確認 check.py 會變紅。"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
CASES = [
    ("兩種結果導向同一個行動", "1-plan.md", "下一季不排 BL-01，先做 BL-06 與 BL-07", "做 BL-01 的原型測試，5 人日內完成"),
    ("研究人日加到 6", "1-plan.md", "| 2.5 |", "| 3.5 |"),
    ("拿掉刪除日期", "1-plan.md", "2027-03-31 刪除", "用完刪除"),
    ("第一題就提到方案", "2-questions.md", "- Q1：上一次替別人訂會議室", "- Q1：先不談 AI，上一次替別人訂會議室"),
    ("只憑許願就判支持", "3-evidence.csv", "C1,還不知道", "C1,支持"),
    ("客服單張數抄錯", "3-evidence.csv", "UX-10=18；UX-07=15；UX-09", "UX-10=81；UX-07=15；UX-09"),
    ("引文改了兩個字", "3-evidence.csv", "「打電話請對方讓給我們」", "「打電話拜託對方讓給我們」"),
    ("四位寫成 67%", "4-conclusion.md", "六位受訪者有四位", "67% 的受訪者"),
    ("結論和判讀表對不上", "4-conclusion.md", "〔C4〕", "〔C3〕"),
]
# 檢查腳本看不出來的錯：格式與出處都對，意思卻是反的。這兩種要靠人讀。
BLIND = [
    ("把「兩分鐘就好了」當成 C4 的支持", [
        ("3-evidence.csv", "C4,還不知道,I03-A2；I02-A3,淑芬的「應該會吧」是假設式問題的回答；Kevin 現在在群組喊一聲「兩分鐘就好了」，未必有動機改",
         "C4,支持,I02-A3,Kevin 說「兩分鐘就好了」，可見一句話最快"),
        ("4-conclusion.md", "- 〔C4〕主管會不會因此自己訂。\n", ""),
        ("4-conclusion.md", "## 不支持", "- 〔C4〕主管會因此自己訂。\n\n## 不支持")]),
    ("門檻低到什麼結果都會過", [("1-plan.md", "14 則以上", "1 則以上"), ("1-plan.md", "不到 14 則", "不到 1 則")]),
]


def run(edits):
    with tempfile.TemporaryDirectory() as t:
        d = Path(shutil.copytree(HERE / "solution", Path(t) / "s"))
        for f, old, new in edits:
            s = (d / f).read_text(encoding="utf-8")
            assert old in s, f"找不到要改的字：{old}"
            (d / f).write_text(s.replace(old, new, 1), encoding="utf-8")
        r = subprocess.run([sys.executable, HERE / "check.py", d], capture_output=True, text=True)
        assert not r.stderr, r.stderr
        return r.returncode, [x.strip()[2:] for x in r.stdout.splitlines() if "✗" in x]


missed = 0
for name, f, old, new in CASES:
    code, why = run([(f, old, new)])
    missed += code == 0
    print(f"  {'變紅' if code else '沒抓到'}  {name}" + (f"｜{why[0][:46]}" if why else ""))
print(f"  {len(CASES)} 種弄壞的方式，漏掉 {missed} 種")
print("[已知的盲點] 格式都對、意思是錯的")
for name, edits in BLIND:
    code, _ = run(edits)
    print(f"  {'變紅' if code else '照樣 PASS'}  {name}")
sys.exit(1 if missed else 0)
