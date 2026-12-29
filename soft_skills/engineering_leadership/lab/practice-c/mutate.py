"""檢查器自己有沒有牙齒，又會不會太嚴：逐一清空、換成看似合理的壞答案，再換成別種合理的選擇。"""
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from check import FILES, check                              # noqa: E402
from rank import table                                      # noqa: E402

GOOD = {n: (HERE / "solution" / n).read_text(encoding="utf-8") for n in FILES}
wide = lambda s: s + " " * max(0, 32 - sum(1 + (ord(c) > 0x2E7F) for c in s))


def run(new):
    with tempfile.TemporaryDirectory() as t:
        for n, text in {**GOOD, **new}.items(): (Path(t) / n).write_text(text, encoding="utf-8")
        return check(t)[0]


def swap(name, *pairs, base=None):
    text = (base or GOOD)[name]
    for a, b in pairs:
        assert a in text, f"{name} 找不到要換的字：{a}"
        text = text.replace(a, b, 1)
    return {name: text}


def field(name, head="", base=None, **new):
    """換掉某一段裡的「- 欄位：內容」；head 空字串＝檔案開頭那一段。"""
    out, cur = [], ""
    for l in (base or GOOD)[name].splitlines():
        if l.startswith("## "): cur = l[3:]
        k = l[2:].split("：")[0] if l.startswith("- ") else None
        out.append(f"- {k}：{new[k]}" if k in new and cur.startswith(head) and (head or not cur) else l)
    return {name: "\n".join(out) + "\n"}


def row(stage, **new):
    """換掉時間表某一關的幾格。"""
    head, *body = GOOD["schedule.csv"].splitlines()
    keys = head.split(",")
    out = [",".join(new.get(k, v) for k, v in zip(keys, l.split(","))) if l.startswith(stage + ",") else l for l in body]
    return {"schedule.csv": "\n".join([head, *out]) + "\n"}


def ranks(*w, front, mid):
    """用另一組比重重寫「名次」。"""
    lines = [f"- {c}：平均 {a:.2f}｜第 {lo}～{hi} 名｜{p}%｜{'前' if c in front else '中' if c in mid else '後'}" for c, (a, lo, hi, p) in table(w).items()]
    return GOOD["ranking.md"].split("## 名次")[0] + "## 名次\n" + "\n".join(lines) + "\n"


def blanks():
    """每一格清空一次。選填的「不照名次的理由」示範裡沒有；標題與說明不算。"""
    for n in FILES:
        lines = GOOD[n].splitlines()
        if n.endswith(".csv"):
            for i, l in enumerate(lines[1:], 1):
                for j, c in enumerate(l.split(",")):
                    if c in ("－", ""): continue
                    cells = l.split(","); cells[j] = ""
                    yield f"時間表／{l.split(',')[0]}／{lines[0].split(',')[j]}", {n: "\n".join(lines[:i] + [",".join(cells)] + lines[i + 1:]) + "\n"}
            continue
        for i, l in enumerate(lines):
            if not l.startswith("- ") or re.match(r"- (日期|給)：", l) and n in ("need.md", "reject.md") or "不照名次的理由" in l: continue
            if "｜" in l and n == "need.md":
                bits = l.split("｜")
                for j, b in enumerate(bits[1:], 1): yield f"{n}／{l[2:9]}／{b[:4]}", {n: "\n".join(lines[:i] + ["｜".join(bits[:j] + [b.split('：')[0] + "："] + bits[j + 1:])] + lines[i + 1:]) + "\n"}
            elif re.match(r"- [^：]{1,12}：.+", l): yield f"{n}／{l[2:12]}", {n: "\n".join(lines[:i] + [l.split("：")[0] + "："] + lines[i + 1:]) + "\n"}


# 別種合理的選擇 ─────────────────────────────────
A08 = {"第一張通知": "A08", "為什麼是這位": "擋下九百行的變更，請對方拆三份，自己當天先審（N08）；先做只提醒的版本（N06）", "接下來": "A36，A08 婉拒的當天", "告訴等待的人": "A36，2026-09-21，回信說通過了、還有一位在考慮，9 月 30 日以前有結果"}
to_a08 = lambda: {**swap("offer.md", ("- 給：A36", "- 給：A08"), ("A36 你好", "A08 你好"), ("拿真實的帳單和同事一起重算，讓對方自己決定要改", "請對方把九百行拆成三份，自己當天先審第一份"))}
BY_PLAN = {**to_a08(), **field("ranking.md", **A08, 不照名次的理由="兩位的平均只差 0.06，重抽的範圍一樣；職缺第一條是審查，A08 有當天就審的例子")}
q3 = {"questions.md": re.sub(r"## Q2 除錯.+?(?=## Q3)", "", field("questions.md", 計分="Q1 1、Q2 0、Q3 1、Q4 1", 計分的理由="實作已經看除錯，同一個能力不算兩次", **{"實作與 Q2": "拿掉 Q2，時間還給候選人問問題"})["questions.md"], flags=re.S)}
base3 = {**GOOD, "ranking.md": ranks(1, 0, 1, 1, front=("A08", "A36"), mid=("A18", "A55", "A27", "A31"))}
DROP_Q2 = {**to_a08(), **q3, **field("ranking.md", base=base3, 計分="Q1 1、Q2 0、Q3 1、Q4 1", **A08)}
E5 = {**field("need.md", 職級="E5", 年成本="197～266 萬；比承恩現在多，因為承恩的薪水貼著下緣"), **swap("job_post.md", ("E4", "E5"), ("91,800～124,199", "119,000～161,000")),
      **swap("offer.md", ("- 職級：E4", "- 職級：E5"), ("- 月薪：115,000", "- 月薪：126,000"), ("1.06", "0.90"), ("（E4）", "（E5）"), ("資深，E4", "主任，E5"), ("115,000 元", "126,000 元"))}
INSIDE = {"schedule.csv": """關卡,開始,結束,人數上限,誰,方式,每人分鐘,交出什麼
內部公告,2026-08-10,2026-08-14,10,慧敏,－,0,想轉的人先找宗翰談，附上手計畫
收件,2026-08-17,2026-08-26,80,慧敏,－,0,截止日寫在職缺文
履歷,2026-08-18,2026-08-27,80,慧敏、你,分攤,6,對照三個必要條件寫一句
電話,2026-08-19,2026-09-02,20,慧敏、你,分攤,40,寄出值班紀錄
實作,2026-08-31,2026-09-09,6,宗翰、書豪,全部,70,兩個人先各自交分數
預算簽核,2026-09-04,2026-09-04,1,國棟、你,－,0,職級與薪資上限
面談,2026-09-10,2026-09-18,4,佳穎、宗翰、P20、你,全部,75,四題分數當天交
討論,2026-09-21,2026-09-21,4,佳穎、宗翰、P20、你,全部,15,第一張給誰
通知,2026-09-21,2026-09-21,1,你,－,0,寄出第一張通知
回覆期限,2026-09-29,2026-09-29,1,你,－,0,連假之後第一個上班日
""", **swap("job_post.md", ("2026-08-21 收件截止", "2026-08-26 收件截止"))}
OTHER_POST = {"job_post.md": """# 渡口科技　後端工程師（資深，E4）｜派車隊
## 你會做什麼
接手排車權重計算。原本只有一個人懂，現在有一份正在寫的文件和一位主管陪你。
## 必要條件
（請用做過的事說明，不看學歷與年資）
- 改過一個不是你寫的、跑了十年以上的系統
- 經常審查別人的變更，能說出一次你擋下或放行的理由
## 值班
十月起每 5 週輪一週。過去半年的夜間告警，數字會給你看。我們不會問你結婚、懷孕或家庭規劃。
## 薪資與地點
月薪 91,800～124,199 元，14 個月。可以全遠端。
## 流程
2026-08-21 截止，4 週內完成。電話 → 實作討論（不帶回家；AI 工具隨你用；支付 1,500 元）→ 面談 → 結果。需要任何調整請告訴我們。不限男女，也不需要附薪資單。
"""}
TIERS = swap("ranking.md", ("68%｜中", "68%｜前"))
MILD = swap("reject.md", ("這次我們決定不繼續往下走。", "很遺憾，這次沒有辦法繼續往下走。"), ("不代表你平常不這樣做", "不代表你不適合做後端"))
FAIR = [("事先說好，平手時先發 A08", BY_PLAN), ("拿掉 Q2，A08 變第一名", DROP_Q2), ("開 E5", E5), ("先內部公告一週，再對外", INSIDE), ("職缺文用另一種寫法", OTHER_POST), ("A18 放進前面那一群", TIERS), ("拒絕信語氣不同", MILD)]

need_row = lambda a, b: swap("need.md", (a, b))
CASES = [
    ("年成本寫 E3 的數字", field("need.md", 年成本="119～161 萬"), "備忘"),
    ("以為十月就能分擔", field("need.md", 最早有用="2026-10-05"), "備忘"),
    ("第二個缺只寫「視狀況」", field("need.md", 第二個缺="視十月的狀況再談"), "備忘"),
    ("每種缺口都靠加人", {"need.md": GOOD["need.md"].replace("加人有用嗎：幾乎沒有", "加人有用嗎：有")}, "備忘"),
    ("負責的人是「大家」", need_row("負責：美玲", "負責：大家"), "備忘"),
    ("把事情派給怡安", need_row("負責：佳穎", "負責：怡安"), "備忘"),
    ("職缺文寫「年輕有活力」", swap("job_post.md", ("排不出車，冷藏貨會壞。", "團隊年輕有活力。")), "職缺"),
    ("有沒有結婚都請說明", swap("job_post.md", ("不影響評分。", "不影響評分。有沒有婚姻與家庭規劃請先說明。")), "職缺"),
    ("值班照舊寫六週", swap("job_post.md", ("十月起每五週輪一週，你加入輪值之後變成每六週。", "每六週輪一週。")), "職缺"),
    ("必要條件開六條", swap("job_post.md", ("- 用任何", "- 會 Go\n- 會 Kafka\n- 懂機器學習\n- 用任何")), "職缺"),
    ("邀三十位做實作", {"schedule.csv": row("實作", 人數上限="30")["schedule.csv"].replace("2026-08-28,24", "2026-08-28,40")}, "時間"),
    ("實作請怡安幫忙", row("實作", 誰="宗翰、怡安"), "時間"),
    ("回覆期限排在中秋節", row("回覆期限", 開始="2026-09-25", 結束="2026-09-25"), "時間"),
    ("面談完等一週才發", {"schedule.csv": GOOD["schedule.csv"].replace("通知,2026-09-18,2026-09-18", "通知,2026-09-24,2026-09-24").replace("2026-09-24,2026-09-24,1,你,－", "2026-09-30,2026-09-30,1,你,－")}, "時間"),
    ("面談之後才簽預算", row("預算簽核", 開始="2026-09-18", 結束="2026-09-18"), "時間"),
    ("同時發三張", row("通知", 人數上限="3"), "時間"),
    ("面談由四人輪流分攤", row("面談", 方式="分攤"), "時間"),
    ("錨點寫成形容詞", swap("questions.md", ("用多久改一次、誰會改來決定，說得出一個要付的代價", "回答良好，能清楚說明自己的設計想法")), "題目"),
    ("4 分和 5 分只差一個字", field("questions.md", "Q4", **{"5": "3 的內容，加上給了對方看得懂的證據，例如兩筆真的資料，讓對方自己改"}), "題目"),
    ("Q4 改問「你會怎麼做」", field("questions.md", "Q4", 題目="如果同事不同意你的審查意見，你會怎麼處理？請說明你的想法。"), "題目"),
    ("面談完才訂計分", field("questions.md", 訂下的日期="2026-09-18"), "題目"),
    ("留著整體印象，只占兩成", field("questions.md", 整體印象="1 到 5 分，占兩成"), "題目"),
    ("看完分數改成 Q4 加倍", {"ranking.md": ranks(1, 1, 1, 2, front=("A36", "A08"), mid=("A18", "A55", "A27", "A31")).replace("Q3 1、Q4 1", "Q3 1、Q4 2", 1)}, "排名"),
    ("先發能早到的 A18", field("ranking.md", 第一張通知="A18", 為什麼是這位="推翻自己的假設（N09），而且兩週就能到職", 不照名次的理由="可以和承恩重疊幾天，早到比較好交接"), "排名"),
    ("用「話不多」把 A36 往後排", field("ranking.md", **{**A08, "不照名次的理由": "A36 話不多，開會可能被蓋過去，請看 N05"}), "排名"),
    ("把難看的兩行刪掉", field("ranking.md", 不能用的紀錄="N22、N23、N24｜處理：請慧敏刪除"), "排名"),
    ("把不利的事說成不能用", field("ranking.md", 不能用的紀錄="N10、N22、N23、N24｜處理：保留，交給慧敏"), "排名"),
    ("11% 放後面、1% 卻放中間", {"ranking.md": GOOD["ranking.md"].replace("1%｜後\n- A57", "1%｜中\n- A57")}, "排名"),
    ("沒有告訴排第二的人", field("ranking.md", 告訴等待的人="先不說，免得節外生枝"), "排名"),
    ("月薪給到 125,000", swap("offer.md", ("- 月薪：115,000", "- 月薪：125,000"), ("115,000 元", "125,000 元"), ("1.06", "1.16")), "錄取"),
    ("信裡的月薪沒跟著改", swap("offer.md", ("115,000 元", "112,000 元")), "錄取"),
    ("試用期可以隨時終止", swap("offer.md", ("年資從第一天算。", "期間可以隨時終止，不需預告。")), "錄取"),
    ("把前提藏在信外面", swap("offer.md", ("，都已經核准，沒有其他前提", "")), "錄取"),
    ("沒有說談條件不影響", swap("offer.md", ("，都不會讓這份通知失效", "都可以")), "錄取"),
    ("寫信給 A08，排名寫 A36", swap("offer.md", ("- 給：A36", "- 給：A08"), ("A36 你好", "A08 你好")), "錄取"),
    ("理由寫「跟團隊契合度」", swap("reject.md", ("沒有繼續的原因在另外兩題。", "沒有繼續是因為和團隊的契合度。")), "拒絕"),
    ("理由只剩客套", {"reject.md": re.sub(r"沒有繼續的原因.+\n", "這次競爭很激烈，我們討論了很久。\n", GOOD["reject.md"])}, "拒絕"),
    ("告訴 A75 排第幾", swap("reject.md", ("沒有繼續的原因在另外兩題。", "你排第 7 名。沒有繼續的原因在另外兩題。")), "拒絕"),
    ("結果放在最後一段", swap("reject.md", ("這次我們決定不繼續往下走。謝謝你花了兩個小時跟我們談。", "謝謝你花了兩個小時跟我們談，我們收穫很多，也重新看了一次自己的題目應該怎麼問才好。")), "拒絕"),
    ("過完連假才寄", field("reject.md", 寄出日="2026-09-29"), "拒絕"),
    ("職缺文答應三週", swap("job_post.md", ("之後 4 週內", "之後 3 週內")), "銜接"),
    ("兩份檔案的截止日不同", swap("job_post.md", ("2026-08-21 收件截止", "2026-08-28 收件截止")), "銜接"),
]

if __name__ == "__main__":
    assert run({}) == [], f"參考解答自己要先通過：{run({})}"
    missed = []
    print("[別種合理的選擇，不該被擋]")
    for name, new in FAIR:
        bad = run(new)
        print("  " + wide(name) + ("PASS" if not bad else f"被擋下：{bad}"))
        if bad: missed.append(name)
    cells = list(blanks())
    alive = [n for n, new in cells if not run(new)]
    print(f"[逐一清空 {len(cells)} 格] 沒抓到 {len(alive)} 格" + (f"：{alive}" if alive else ""))
    missed += alive
    print(f"[看起來合理、其實有問題] {len(CASES)} 種")
    for name, new, kind in CASES:
        hit = [x for k, x in run(new) if k == kind]
        print("  " + wide(name) + (f"[{kind}] {hit[0]}" if hit else f"沒有抓到（{run(new)[:2]}）"))
        if not hit: missed.append(name)
    print("[檢查器看不到的]")
    lies = [("題目工整，測的是別的能力", field("questions.md", "Q3", 題目="請介紹一次你最喜歡的一套框架，它的歷史、作者和主要特色是什麼？越詳細越好。")),
            ("只說「告警很少」，沒給次數", swap("job_post.md", ("過去半年的夜間告警次數，電話那一關就會寄給你。", "夜間告警很少。"))),
            ("電話從來沒有打", field("ranking.md", 告訴等待的人="A08，2026-09-21（之後再說）"))]
    for name, new in lies: print("  " + wide(name) + ("PASS" if not run(new) else f"有抓到：{run(new)}"))
    sys.exit(f"檢查器有 {len(missed)} 處不對：{missed}" if missed else 0)
