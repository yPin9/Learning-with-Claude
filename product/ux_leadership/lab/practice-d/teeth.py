"""把參考解答複製到暫存目錄，每次只弄壞一處，確認 check.py 會變紅；再示範它看不出來的錯。"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
CASES = [
    ("現況抄成送出後的成功率", [("1-goals.json", '"baseline": 60.4', '"baseline": 73.5')]),
    ("目標只比現況高 2 個百分點", [("1-goals.json", '"target": 64', '"target": 62')]),
    ("客服單張數抄錯", [("2-backlog.csv", "UX-05=34", "UX-05=43")]),
    ("引用不存在的回答", [("2-backlog.csv", "I06-A5", "I06-A9")]),
    ("只憑業務轉述就排進來", [("2-backlog.csv", "N1；N2；I03-A5", "N7；I03-A3")]),
    ("把替代時段塞進第二版", [("3-stories.csv", "both,4,3,以後,BL-06", "both,4,3,2,BL-06")]),
    ("標案那張排到三月", [("3-stories.csv", "both,5,0,2,BL-08", "both,5,0,3,BL-08"), ("2-backlog.csv", "BL-08,做,7,2", "BL-08,做,7,3")]),
    ("偷偷把估計改小", [("3-stories.csv", "both,5,0,2,BL-08", "both,2,0,2,BL-08")]),
    ("第一版忘了要開會的人", [("3-stories.csv", "有沒有取消,proxy,1,0,1", "有沒有取消,proxy,1,0,2")]),
    ("加購的決定人寫業務主管", [("DR-BL-12.md", "決定人：產品負責人", "決定人：業務主管")]),
    ("決策紀錄和 backlog 不同調", [("DR-BL-08.md", "決定：做。7 人日", "決定：部分。2 人日")]),
    ("不做的項目沒有回來的條件", [("2-backlog.csv", "找到那 2 次的原話，而且說得出現在怎麼用人力補救", "視情況調整")]),
    ("敏感度全部寫不變", [("2-sensitivity.csv", ",換,S16,S15,", ",不變,,,"), ("2-sensitivity.csv", ",換,S20,S15；S03,", ",不變,,,"), ("2-sensitivity.csv", ",換,S16,,", ",不變,,,")]),
    ("提案的目標沒有跟著改", [("4-proposal.md", "到 64%", "到 66%")]),
    ("提案暗示會降低流失", [("4-proposal.md", "這會不會降低流失，手上沒有資料，所以不拿它當理由。", "訂得到房，流失自然會下降。")]),
]
# 每一份都 PASS，但不該放行。這幾種要靠人讀。
BLIND = [
    ("照抄 Ch 21 的 66%，日期寫法卻排在三月底", [("1-goals.json", '"target": 64', '"target": 66'), ("1-goals.json", "→ 64%", "→ 66%"), ("4-proposal.md", "到 64%", "到 66%")]),
    ("證據存在，但和這一項無關", [("2-backlog.csv", "N1；N2；I03-A5", "I04-A6")]),
    ("新卡 S21 只估 1 人日，其實還要做登入與權限", [("3-stories.csv", "登入後看得到這一筆現在的時間、房間與有沒有取消", "登入後可以改時間、取消，並通知所有與會的人")]),
]
# 和參考解答不同、但說得通的決定，要放行：只做選單，這次不投標。
OTHER = ("BL-08 只做 S19（2 人日），這次不投標", [
    ("3-stories.csv", "both,5,0,2,BL-08", "both,5,0,以後,BL-08"),
    ("2-backlog.csv", "BL-08,做,7,2,", "BL-08,部分,2,1,"), ("2-backlog.csv", "放進第一版先做,", "放進第一版先做,2027-06-30 前有下一個標案就補做 S20"),
    ("2-sensitivity.csv", "換,S20,S15；S03,", "不變,,,"),
    ("DR-BL-08.md", "決定：做。7 人日，2027-02-26 以前全部上線，留一週錄影與送件", "決定：部分。2 人日，這次不投標"),
    ("4-proposal.md", "〔BL-08〕7 人日", "〔BL-08〕2 人日"), ("4-proposal.md", "核准 24 人日", "核准 19 人日")])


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
for name, edits in CASES:
    code, why = run(edits)
    missed += code == 0
    print(f"  {'變紅' if code else '沒抓到'}  {name}" + (f"｜{why[0][:52]}" if why else ""))
print(f"  {len(CASES)} 種弄壞的方式，漏掉 {missed} 種")
print("[不同的決定] 說得通就放行")
code, why = run(OTHER[1])
missed += code
print(f"  {'擋錯了' if code else 'PASS'}  {OTHER[0]}" + (f"｜{why}" if why else ""))
print("[已知的盲點] 每一份都對得上，判斷是錯的")
for name, edits in BLIND:
    code, why = run(edits)
    print(f"  {'變紅' if code else '照樣 PASS'}  {name}" + (f"｜{why[0]}" if why else ""))
sys.exit(1 if missed else 0)
