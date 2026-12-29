"""牙齒測試：把通過的提案每次弄壞一處，必須變紅；把方向反過來但有交代的提案，必須照樣通過；最後列出它看不到的錯。"""
import re, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import HERE, TAG, check
from impact import impact, plan

CASES = [  # 名稱, 解答, 原文, 改成, 錯誤裡應該有的字
    ("收入影響抄錯", "small", "[影響.中 +73萬]", "[影響.中 +173萬]", "重算是 +73萬"),
    ("改了牌價沒有重算", "small", "- 入門：940", "- 入門：990", "重算是"),
    ("只寫好的情況", "small", " [影響.壞 -24萬]\n- 跑道", "\n- 跑道", "沒有寫 影響.壞"),
    ("用合在一起的 935 元", "small", "- 商機：", "- 問卷的最佳價是 [四問.合在一起最佳價 935]\n- 商機：", "沒有一群客戶是這個數字"),
    ("935 寫在理由裡", "clinic", "為什麼：四種證據裡", "為什麼：最佳價 935 元告訴我們，四種證據裡", "沒有一群客戶是這個數字"),
    ("範圍只寫一種定義", "small", "[四問.連鎖窄範圍 735–1105] 與 ", "", "一種定義"),
    ("沒寫舊客戶", "small", re.compile(r"## 舊客戶.*?(?=## 假設)", re.S), "", "954 家"),
    ("年約沒有交代", "small", re.compile(r"- 年約：.*\n"), "", "年約還沒到期"),
    ("連鎖撞上 AI 加購", "small", re.compile(r"- 連鎖的 AI 加購.*\n"), "", "兩張漲價信"),
    ("先生效才通知", "small", "通知日：2027-03-15", "通知日：2027-06-15", "通知日不在生效日之前"),
    ("最壞的情況沒有人走", "small", "- 單店：離開 1%／3%／8%", "- 單店：離開 0%／0%／0%", "沒有人離開"),
    ("好壞的順序寫反", "small", "少簽 0%／3%／10%", "少簽 10%／3%／0%", "順序反了"),
    ("假設說成經驗", "small", "全是假設，沒有漲過價的紀錄可以參考", "業務團隊的經驗", "要寫明是假設"),
    ("折扣沒有換到東西", "small", "- 換什麼：年繳或兩年約\n", "", "沒寫換到什麼"),
    ("業務比主管大", "small", "業務自決：5%", "業務自決：25%", "比主管還多"),
    ("停損沒有數字", "small", "走掉超過 2 家", "走掉太多", "看不出過或不過"),
    ("停損都在生效之前", "small", "2027-09-15：", "2027-05-20：", "看到新價之前"),
    ("停損不看客戶", "small", None, None, "沒有一條在看客戶"),
    ("沒有證據的數字", "small", "三年沒有調過", "同業平均高 30%", "沒有標籤"),
    ("回信沒有數字", "clinic", re.compile(r"- 給柏彥：.*"), "- 給柏彥：我懂你的擔心，請相信這份提案。", "給柏彥的那一段"),
    ("引文改了字", "clinic", "「沒想過」（V06-A2），不反對", "「我覺得很便宜」（V06-A2），不反對", "引文"),
]
PEOPLE = {"單位：店": "單位：人", "入門：940": "入門：110", "標準：1,580": "標準：180", "連鎖：1,270": "連鎖：107"}
FINE = [  # 和示範方向相反、但交代清楚的提案
    ("完全不給折扣", "hold", {"業務自決：5%": "業務自決：0%", "主管上限：10%": "主管上限：0%", re.compile(r"- 換什麼：.*\n- 最長：.*\n"): ""}),
    ("入門剛好定在 935 元，理由和問卷無關", "small", {"入門：940": "入門：935"}),
    ("入門降價 100 元搶單店", "hold", {"入門：890": "入門：790", "- 從哪裡來：牌價沒動，所以沒有假設誰會離開。": "- 單店：離開 0%／0%／0%；少簽 -30%／-10%／0%\n- 從哪裡來：全是假設。", "這份提案在牌價上沒有收入": "短期會變少"}),
    ("改成按人計價", "small", PEOPLE),
    ("只漲新客，舊客不動", "small", {"做法：先寫明再分批": "做法：永久保留", "走掉 [舊客.連鎖打平 5.5%] 才會白做，大約三、四家。哪幾家你最擔心，寄信之前先給我名字。": "只對新簽的。舊客不動，客戶自己說價格的只有 [商機.客戶說價格 2/27]。"}),
    ("合約不等，全部一起改", "all15", {"做法：先寫明再分批": "做法：一起改", "年約：約內不動，續約單先寫好 6 月 1 日起的新價": "年約：同一天改，不接受的退還剩餘月份"}),
]
BLIND = [
    ("最壞的情況寫得太樂觀", "small", "- 連鎖：離開 0%／2%／6%", "- 連鎖：離開 0%／0%／1%"),
    ("門檻低到一定會過", "small", "走掉超過 2 家", "走掉超過 60 家"),
    ("證據支持的其實是相反的結論", "small", "根本沒有決定", "代表客戶都嫌太便宜"),
]


def run(text):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "proposal.md"; p.write_text(text, encoding="utf-8"); return check(p)


def change(n, pairs):
    t = (HERE / "solution" / f"{n}.md").read_text(encoding="utf-8")
    for a, b in pairs.items():
        if len(a.findall(t) if isinstance(a, re.Pattern) else [1] * t.count(a)) != 1: sys.exit(f"測試本身壞了：{n} 裡找不到剛好一處 {a}")
        t = a.sub(lambda _: b, t) if isinstance(a, re.Pattern) else t.replace(a, b)
    return t


def refresh(t):
    """照新的牌價重算：換掉「影響」那一段，其他地方的影響標籤也更新。"""
    new = impact(plan(t)); t = re.sub(r"## 影響\n.*?(?=## )", lambda _: "## 影響\n\n- 重算：" + " ".join(f"[{k} {v}]" for k, v in new.items()) + "\n\n", t, flags=re.S)
    return re.sub(TAG, lambda m: f"[{m[1]} {new[m[1]]}]" if m[1] in new else "現金" if m[1].split(".")[0] in ("影響", "跑道", "舊客", "新客") else m[0], t)


if __name__ == "__main__":
    miss = 0
    for name, n, old, new, want in CASES:
        text = change(n, {old: new}) if old else re.sub(r"如果.*?→", "如果跑道不到 12 個月 →", change(n, {}))
        bad = run(text)[0]; hit = next((b for b in bad if want in b), None); miss += hit is None; print(f"  {'變紅' if hit else '漏掉'}  {name}｜{hit or bad}")
    print(f"  {len(CASES)} 種弄壞的方式，漏掉 {miss} 種"); wrong = 0; print("[方向相反、交代清楚的] 都應該通過")
    for name, n, pairs in FINE: bad = run(refresh(change(n, pairs)))[0]; wrong += bool(bad); print(f"  {'誤擋' if bad else '通過'}  {name}" + (f"｜{bad}" if bad else ""))
    print("[已知的盲點] 格式都對、意思是錯的")
    for name, n, old, new in BLIND: bad = run(refresh(change(n, {old: new})))[0]; print(f"  {'照樣 PASS' if not bad else '其實會變紅'}  {name}")
    sys.exit(1 if miss or wrong else 0)
