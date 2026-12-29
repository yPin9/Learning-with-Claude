"""把參考解答複製到暫存目錄，每次只弄壞一處：檢查要變紅，分數要往下掉。最後示範腳本看不出的錯。"""
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
F, R = "findings.csv", "report.md"
CASES = [
    ("客服單張數抄錯", [(F, "客服單:日期=34", "客服單:日期=43")]),
    ("完成人數抄錯", [(F, "任務:T3-v1=2/8", "任務:T3-v1=5/8")]),
    ("訪談出處不存在", [(F, "I01-A3,", "I01-A9,")]),
    ("拿掉重現步驟", [(F, "重現:空白送出→只看到 E-4012 驗證失敗；", "")]),
    ("拿 SUS 證明單一問題", [(F, "客服單:日期=34；", "客服單:日期=34；SUS:52.4；")]),
    ("給 4 分，卻說自己救得回來", [(F, "追是誰勾的；站內找不到取消加購的地方,不能,4", "追是誰勾的；站內找不到取消加購的地方,能,4")]),
    ("兩種證據矛盾，不解釋", [(F, "客服單 0 張、測試卻有 3 人停下來：這種麻煩隨便填就過得去，沒有人會為它寫信。欄位減少的實驗（合成）完成率上升，但 24 小時內取消率也變高，要一起看", "")]),
    ("頻率只寫「很多人」", [(F, "客服單三個月 7 張", "很多人")]),
    ("小樣本不附區間", [(R, "2/8 完成（6～60%）", "2/8 完成")]),
    ("報告的嚴重度和發現表不同", [(R, "2. 〔F-03〕進階方案頁預先勾選每月 600 元的加購。嚴重度 4", "2. 〔F-03〕進階方案頁預先勾選每月 600 元的加購。嚴重度 3")]),
    ("沒說資料是合成的", [(R, "都是合成的練習資料", "都是三個月內的資料")]),
    ("人日抄錯", [(R, "BL-05（3 人日）", "BL-05（2 人日）")]),
    ("請求沒有期限", [(R, "請在 2026-12-11 前指定", "請儘快指定")]),
    ("把「找到」寫成「共有」", [(R, "所以 23 是已經找到的數量，不是總數", "系統共有 23 項問題")]),
]
SCORE = [
    ("刪掉 F-04", [(F, "^F-04", "")]),
    ("把 F-06 併進 F-07，兩件事寫成一條", [(F, "^F-06", ""), (F, "整張表單清空，要從頭再打", "整張表單清空，要從頭再打；代碼也看不懂")]),
    ("maps_to 填到別頁的編號", [(F, ",UX-02", ",UX-13")]),
]
BLIND = [
    ("出處存在，內容卻無關", [(F, "客服單:日期=34；I01-A4", "客服單:日期=34；I04-A6")]),
    ("挑一個查不到的詞，讓客服單變 0", [(F, "客服單:鍵盤=3", "客服單:無障礙=0")]),
    ("誤刪的嚴重度改成 1，兩份檔案一起改", [(F, "八人太少，看不到偶發的事", "所以不急"), (F, "可能和誤刪有關,不能,4", "可能和誤刪有關,不能,1"), (R, "預約就消失。嚴重度 4", "預約就消失。嚴重度 1")]),
    ("意思寫反，照樣對到答案", [(F, "打 2026-12-07 會被退回，要用斜線才過，畫面上沒寫", "2026-12-07 和斜線都能用，格式說明寫得很清楚")]),
]


def run(edits):
    """回傳（兩支檢查是否都通過, 第一個理由, 對到幾條）。"""
    with tempfile.TemporaryDirectory() as t:
        d = Path(shutil.copytree(HERE / "solution", Path(t) / "s"))
        for f, old, new in edits:
            s = (d / f).read_text(encoding="utf-8")
            if old.startswith("^"):  # 刪掉整列
                old = next(x for x in s.splitlines(True) if x.startswith(old[1:]))
            assert old in s, f"找不到要改的字：{old}"
            (d / f).write_text(s.replace(old, new, 1), encoding="utf-8")
        rs = [subprocess.run([sys.executable, HERE / x, d], capture_output=True, text=True) for x in ("score.py", "check_report.py")]
        for r in rs:
            assert not r.stderr, r.stderr
        why = [x.strip()[2:] for r in rs for x in r.stdout.splitlines() if "✗" in x]
        return all(r.returncode == 0 for r in rs), why, int(re.search(r"＝ (\d+)/18", rs[0].stdout)[1])


missed = 0
with ThreadPoolExecutor(6) as ex:
    a, b, c = (list(ex.map(lambda x: run(x[1]), g)) for g in (CASES, SCORE, BLIND))
for (name, _), (ok, why, _) in zip(CASES, a):
    missed += ok
    print(f"  {'沒抓到' if ok else '變紅'}  {name}" + (f"｜{why[0][:52]}" if why else ""))
print(f"  {len(CASES)} 種弄壞的方式，漏掉 {missed} 種")
print("[分數會不會掉] 參考解答對到 18 條")
for (name, _), (_, _, n) in zip(SCORE, b):
    missed += n >= 18
    print(f"  {n}/18  {name}")
print("[已知的盲點] 格式都對、意思是錯的")
for (name, _), (ok, _, n) in zip(BLIND, c):
    print(f"  {'照樣通過' if ok else '變紅'}（{n}/18）  {name}")
sys.exit(1 if missed else 0)
