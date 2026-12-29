"""牙齒測試：弄壞一處要變紅、合理的不同答案要照樣通過，最後列出看不到的錯。"""
import re, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import check
from methods import DECK, methods
HERE = Path(__file__).resolve().parent
sol = lambda n: (HERE / "solution" / f"{n}.md").read_text(encoding="utf-8")
BREAK = [  # 名稱, 解答, 原文, 改成, 應該出現在錯誤裡的字
    ("重算結果抄錯", "conditional", "- 改用：[淨留存.期末÷期初 91%]", "- 改用：[淨留存.期末÷期初 95%]", "重算不是 95%"),
    ("單位寫錯", "conditional", "- 改用：[回本.新客起始毛利計入流失 17個月]", "- 改用：[回本.新客起始毛利計入流失 17%]", "重算不是 17%"),
    ("算法名稱打錯", "pass", "- 改用：[淨留存.毛留存 81%]", "- 改用：[淨留存.GRR 81%]", "沒有「淨留存.GRR」"),
    ("說不出原本怎麼算的", "conditional", "[AI.成本÷加購客戶全部月費 94%]，", "分母可能有問題，", "重現簡報數字的算法標籤"),
    ("猜的算法重現不了", "conditional", "怎麼來的：[失望.使用滿一年的 48%]", "怎麼來的：[失望.補習班 42%]", "重現不出 48%"),
    ("把對的說成錯的", "conditional", "- 判定：站得住", "- 判定：算錯", "沒有算錯"),
    ("把錯的放過", "pass", "- 判定：要補口徑\n- 改用：[留存", "- 判定：站得住\n- 改用：[留存", "說得出名字的毛病"),
    ("換成另一個有毛病的", "go", "- 改用：[比值.毛利÷流失率÷完整成本 3.6倍]", "- 改用：[比值.毛利÷流失率÷廣告 10.5倍]", "還是有問題的算法"),
    ("改寫沒有分母", "conditional", "全部 [家數.問卷 169份] 回覆裡 ", "", "沒有說分母是誰"),
    ("改寫沒有標籤", "go", "[回本.新客起始毛利 13個月] 回本，", "13 個月回本，", "沒有標籤"),
    ("不能說留白", "conditional", re.compile(r"- 不能說：AI 已經在賺錢.*"), "- 不能說：", "缺 不能說"),
    ("漏掉一張", "conditional", "## 4b 回本", "## 回本", "沒有「4b 回本」"),
    ("結論只罵不給數字", "pass", re.compile(r"- 理由：老客戶.*"), "- 理由：七個數字全部灌水", "至少用到兩張投影片"),
    ("沒替對方說一句", "pass", re.compile(r"- 替對方說一句：.*"), "- 替對方說一句：簡報做得很漂亮", "站得住的數字"),
    ("用灌水的數字替對方說話", "pass", re.compile(r"- 替對方說一句：.*"), "- 替對方說一句：[淨留存.只算倖存者 112%] 很不錯", "站得住的數字"),
    ("改變看法沒有數字", "pass", re.compile(r"- 會改變看法：.*"), "- 會改變看法：如果對方態度改善 → 再聊", "（有數字）"),
    ("自訂算法沒有說明", "pass", "- 改用：[淨留存.毛留存 81%]", "- 改用：[淨留存.毛留存 81%]，[自訂.前三大以外 80%]", "自訂算法"),
]
FINE = [  # 不同但合理：都要照樣 PASS
    ("立場換成繼續談", "pass", "- 立場：先不談", "- 立場：繼續談"),
    ("留存改用含團購的存活曲線", "pass", "[留存.只看來滿一年的 64%]。", "[留存.只看來滿一年的 64%]，存活曲線是 [留存.滿12個月存活曲線 65%]。"),
    ("四捨五入差一點", "conditional", "- 改用：[留存.滿12個月存活曲線不含團購 64%]", "- 改用：[留存.滿12個月存活曲線不含團購 64.1%]"),
    ("回本無條件捨去", "pass", "- 改用：[回本.新客起始毛利 13個月]", "- 改用：[回本.新客起始毛利 12.7個月]"),
    ("成長判成要補口徑", "conditional", "- 判定：站得住", "- 判定：要補口徑，九月有團購"),
    ("PMF 判成算錯", "conditional", "- 判定：要補口徑\n- 改用：[失望", "- 判定：算錯\n- 改用：[失望"),
    ("AI 只報倒貼家數", "pass", "讓公司倒貼，整體毛利率 [AI.成本÷加購費 42%]。", "讓公司倒貼。"),
    ("自己發明一種算法並寫清楚", "pass", "- 立場：先不談", "- 自訂算法：補習班回本＝業務與到府設定全部算給補習班和連鎖，廣告照家數分\n- 立場：先不談，補習班自己算是 [自訂.補習班回本 11個月]"),
]
BLIND = [
    ("罵得沒有根據", "pass", "這一塊做得不差", "可惜創辦人一看就不老實"),
    ("不能說寫了廢話", "conditional", re.compile(r"- 不能說：今年花的錢.*"), "- 不能說：任何沒有經過仔細確認的說法，都應該審慎"),
    ("門檻一定不會觸發", "conditional", "走掉的超過 25 家", "走掉的超過 84 家"),
]


def run(text):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "a.md"; p.write_text(text, encoding="utf-8"); return check(p)[0]


def change(n, old, new):
    t = sol(n); hits = len(old.findall(t)) if hasattr(old, "findall") else t.count(old)
    if hits != 1: sys.exit(f"測試本身壞了：{n} 裡「{getattr(old, 'pattern', old)}」出現 {hits} 次")
    return old.sub(new, t) if hasattr(old, "sub") else t.replace(old, new)


deck = (HERE / "data" / "deck.md").read_text(encoding="utf-8").replace(" ", ""); M = {k: v[0] for k, v in methods().items()}
lost = [k for k, v in DECK.items() if v not in deck or not any(x == v and n.startswith(k + ".") for n, x in M.items())]
print(f"[簡報] 七個數字都能從資料重現：{'是' if not lost else '不行，' + '、'.join(lost)}")
print("[弄壞一處]"); miss = 0
for name, n, old, new, want in BREAK:
    bad = run(change(n, old, new)); hit = next((b for b in bad if want in b), None); miss += hit is None; print(f"  {'變紅' if hit else '漏掉'}  {name}｜{hit or bad}")
print("[不同但合理]"); wrong = 0
for name, n, old, new in FINE: bad = run(change(n, old, new)); wrong += bool(bad); print(f"  {'照樣 PASS' if not bad else '誤擋'}  {name}" + (f"｜{bad}" if bad else ""))
print(f"  {len(BREAK)} 種弄壞的方式漏掉 {miss} 種；{len(FINE)} 種合理的寫法誤擋 {wrong} 種")
print("[已知的盲點]")
for name, n, old, new in BLIND: print(f"  {'照樣 PASS' if not run(change(n, old, new)) else '其實會變紅'}  {name}")
sys.exit(1 if miss or wrong or lost else 0)
