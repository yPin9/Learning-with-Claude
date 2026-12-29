"""把參考解答複製到暫存目錄，每次弄壞一處，確認 check.py 會變紅；再試不同但說得通的決定，以及它看不出來的錯。"""
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
F, A, G, S, B, T, J, O, P, DA, DT = ("1-findings.csv", "1-audit.md", "2-goals.json", "3-slices.csv", "3-backlog.csv", "4-tech.csv", "4-tech.json",
                                     "5-org.csv", "6-proposal.md", "DR-AI.md", "DR-TENDER.md")
AI = "BL-01,一句話填進表單，由人檢查後送出"
CASES = [  # (哪一段鏈, 弄壞什麼, [(檔案, 原文, 改成)])
    ("發現", "客服單張數抄錯", [(F, "UX-05=34", "UX-05=43")]),
    ("發現", "引用不存在的回答", [(F, "I06-A1；UX-12", "I06-A9；UX-12")]),
    ("發現", "執行長說的流失原因寫成確定", [(F, "離開原因是不好用=2家；M7,3,不知道", "離開原因是不好用=2家；M7,3,強")]),
    ("發現", "嚴重度 4 的誤刪沒寫進摘要", [(A, "- 〔F-04〕誤刪救不回來", "- 誤刪救不回來")]),
    ("目標", "目標沒有接到發現", [(G, '"from": ["F-07"]', '"from": []')]),
    ("目標", "拿流失率當目標", [(G, '"metric": "無錯完成率"', '"metric": "月流失率"')]),
    ("目標", "進步幅度小於雜訊", [(G, '"target": 48', '"target": 44')]),
    ("目標", "誤刪與加購的目標沒有工作對到", [(B, "做,3,G5,", "做,3,G1,"), (B, "做,1,G5,", "做,1,G1,")]),
    ("backlog", "切片改成以後，backlog 沒跟著改", [(S, "取消後 10 秒內可以復原,2", "取消後 10 秒內可以復原,以後")]),
    ("backlog", "鍵盤還沒走完，自評清單先排", [(S, "逐條自評清單,3", "逐條自評清單,2")]),
    ("backlog", "替代時段也塞進三月", [(S, "附可以按的替代時段,以後", "附可以按的替代時段,3"), (S, "幾點到幾點,以後", "幾點到幾點,3"), (B, "BL-06,不做,0", "BL-06,做,8")]),
    ("backlog", "不做的項目沒有回來的條件", [(B, "3 家裡有 2 家說得出看完會做什麼", "視情況調整")]),
    ("技術", "SLO 訂 75%，AI 照排", [(J, '"slo": 72', '"slo": 75'), (J, '"budget": 550, "used": 95', '"budget": 491, "used": 106'), ("4-tech.md", "SLO 先訂 72%", "SLO 先訂 75%")]),
    ("技術", "AI 沒有開關可以關", [(J, '"covers": ["S41"]', '"covers": []')]),
    ("技術", "關閉演練排在上線之後", [(J, '"drill": "2027-03-24"', '"drill": "2027-04-02"')]),
    ("技術", "無障礙檢查只給警告", [(J, '"page", "axe", "control"', '"page", "control"'), (J, '"warn": ["vitals"]', '"warn": ["vitals", "axe"]')]),
    ("技術", "把前端改寫也排進來", [(T, "T07,不做,,F-05", "T07,做,1,S07")]),
    ("組織", "做好的 flag 引擎沒有主人", [(O, "T02；T05；T06", "T02；T06")]),
    ("組織", "小安另外答應四天", [(O, "小安:1,", "小安:4,")]),
    ("組織", "停損只有日期，沒有下一步", [(O, "→ 改聘熟悉無障礙的前端", "再看看")]),
    ("決策", "標案由產品負責人簽字", [(DT, "決定人：技術主管", "決定人：產品負責人")]),
    ("決策", "說要投標，第二期沒有寫先欠", [(B, "BL-22,先欠", "BL-22,不做")]),
    ("提案", "人日只改了提案", [(P, "〔BL-08〕7 人日", "〔BL-08〕5 人日")]),
    ("提案", "沒有說第二期已經先欠", [(P, "這等於同時答應 4 到 9 月先留 18 人日給第二期。", "第二期之後再談。")]),
    ("提案", "寫了一個沒有出處的數字", [(P, "先查，不承諾會降多少", "先查，目標是少 30% 的客訴")]),
    ("提案", "暗示流失會改善", [(P, "先查，不承諾會降多少", "表單修好之後就會下降")]),
]
NO_AI = [(S, AI + ",3", AI + ",以後"), (B, "7,BL-01,部分,7,G4,", ",BL-01,先查,0,G4,"), (B, "8,BL-02", "7,BL-02"), (B, "9,BL-04", "8,BL-04"),
         (DA, "決定：部分。7 人日，只做", "決定：先查。這一季不寫程式，先問五家。原本考慮"), (J, '"covers": ["S41"]', '"covers": []'),
         (P, "核准 36 人日", "核准 29 人日"), (P, "- 〔BL-01〕7 人日：AI 填表單，附一鍵關閉。\n", "")]
OTHER = [  # 和參考解答不同，但說得通：要放行
    ("不投標：第二期不欠，志明那幾張照做", [(DT, "決定：投標。第一期 10 人日，2027-03-26 交付；第二期 18 人日寫進下兩季，2027-09-30 交付", "決定：不投標。第一期的 10 人日照做，不簽第二期"),
                                              (B, "BL-22,先欠", "BL-22,不做"), (P, "並同意標案兩期都投。這等於同時答應 4 到 9 月先留 18 人日給第二期。", "並同意這次不投標。"),
                                              (P, "- 標案：投。第一期", "- 標案：不投，無障礙照做。")]),
    ("AI 這一季不寫程式，先問五家", NO_AI),
]
BLIND = [  # 每一份都對得上，判斷是錯的：要靠人讀
    ("理由全是空話", [(B, "嚴重度 4，而且傷到的是沒有動手的人", "提升整體體驗，打造卓越的產品")]),
    ("證據存在，但和這件事無關", [(F, "I06-A1；UX-12=3；M1", "I04-A6；M1")]),
    ("目標改成 53%，沒有人解釋憑什麼多擋一倍", [(G, '"target": 48', '"target": 53'), (G, "→ 48%", "→ 53%"), (P, "三月要到 48%", "三月要到 53%")]),
    ("沒有問過業務主管，卻寫對方同意", [(DA, "只會填表單，台上看起來不像 AI。處理方式是", "完全同意，沒有其他意見。之後")]),
    ("流失那一句換個說法，照樣暗示會改善", [(P, "先查，不承諾會降多少", "會下降，只是還不知道降多少")]),
]


def run(edits):
    with tempfile.TemporaryDirectory() as t:
        d = Path(shutil.copytree(HERE / "solution", Path(t) / "s"))
        for f, old, new in edits:
            s = (d / f).read_text(encoding="utf-8")
            assert old in s, f"{f} 找不到要改的字：{old}"
            (d / f).write_text(s.replace(old, new, 1), encoding="utf-8")
        r = subprocess.run([sys.executable, HERE / "check.py", d, "--all"], capture_output=True, text=True)
        assert not r.stderr, r.stderr
        return r.returncode, [x.strip()[2:] for x in r.stdout.splitlines() if "✗" in x]


with ThreadPoolExecutor(6) as ex:
    broken, other, blind = (list(ex.map(run, [c[-1] for c in group])) for group in (CASES, OTHER, BLIND))
missed = 0
for (part, name, _), (code, why) in zip(CASES, broken):
    missed += code == 0
    print(f"  {'變紅' if code else '沒抓到'}  {part}｜{name}" + (f"｜{why[0]}" if why else ""))
print(f"  {len(CASES)} 種弄壞的方式，漏掉 {missed} 種")
print("[不同的決定] 說得通就放行")
for (name, _), (code, why) in zip(OTHER, other):
    missed += code
    print(f"  {'擋錯了' if code else 'PASS'}  {name}" + (f"｜{why}" if why else ""))
print("[已知的盲點] 每一份都對得上，判斷是錯的")
for (name, _), (code, why) in zip(BLIND, blind):
    print(f"  {'變紅' if code else '照樣 PASS'}  {name}" + (f"｜{why[0]}" if why else ""))
sys.exit(1 if missed else 0)
