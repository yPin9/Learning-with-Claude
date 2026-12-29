"""牙齒測試：把通過的解答每次弄壞一處，檢查必須變紅，而且要紅在對的地方。最後列出它看不到的錯。"""
import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import HERE, check

sol = lambda n: (HERE / "solution" / f"{n}.md").read_text(encoding="utf-8")
CASES = [  # 名稱, 解答, 原文, 改成, 應該出現在錯誤裡的字
    ("數字抄錯", "clinic", "[診所.滿12月還在 92%]", "[診所.滿12月還在 95%]", "重算是 92%"),
    ("數字沒有標籤", "clinic", "[診所.滿12月還在 92%]", "92%", "沒有標籤"),
    ("名單只寫合計", "clinic", "；名單上介紹來的 [名單.介紹來願意談 6/9]，名冊來的 [名單.名冊來願意談 1/8]，合計", "；名單上", "沒有分開"),
    ("引文改了一個字", "clinic", "「我們護理長有一個群組」", "「我們護理長都有一個群組」", "引文"),
    ("引用別的客群", "multi", "「這家店缺人要跟那家店借」（N02-A2）", "「大概二十分鐘」（V02-A1）", "沒有任何一位多店說過"),
    ("困難寫成解法", "clinic", "困難：診所留得最久，", "困難：我們缺少診所專用版，", "寫成了缺少某個解法"),
    ("沒有門檻", "single", "差不到 10 個百分點", "差不多", "沒有數字門檻"),
    ("對手只寫競品", "multi", "試算表＋群組；已經買過系統的，是排班工具乙", "排班工具乙", "沒有把客戶現在的做法"),
    ("把交接當成獨有", "clinic", "C2 排得快，現在就有；", "C3 換人隔天就會排；", "C3 不是獨有"),
    ("把還沒做的當成現在有", "clinic", "，要先做，也是客戶最想要的", "", "我們現在做不到"),
    ("少交代一個客群", "clinic", "- 多店：[多店.現有家數 141]", "- 其餘：[多店.現有家數 141]", "沒有交代多店"),
    ("放棄寫成兼顧", "chain", "跟診配對不做，名單上願意談的先介紹自助註冊", "跟診配對晚一點做，兩邊都會兼顧", "沒有說清楚"),
    ("沒有人失望", "chain", "曉蓉和子晴。", "沒有人。", "要寫名字"),
    ("回來的條件沒有數字", "chain", "和導入有關的不到 8 通 →", "反應不好 →", "看不出過或不過"),
    ("第一次檢查太晚", "multi", "2027-02-26：", "2027-10-29：", None),
    ("日期不存在", "clinic", "2027-03-31：", "2027-02-30：", "格式要是"),
    ("沒有一條會換客群", "clinic", "，改選連鎖。", "。", "改選別的客群"),
    ("只剩標題", "clinic", None, "# 2027 年主攻：診所\n", "是空的"),
]
BLIND = [
    ("門檻低到一定會過", "chain", "和導入有關的不到 8 通 →", "和導入有關的不到 1 通 →"),
    ("把反對的話當成支持", "multi", "價值：借一個人從兩個畫面加一通電話，變成看一眼。", "價值：老闆很滿意，「換過一次，店長罵了我一個月」（N02-A3）。"),
    ("放棄的理由是編的", "single", "靠介紹來，不做專用功能，也不主動找", "已經飽和，全台灣的診所都用過了，不用再找"),
]


def run(text):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "page.md"; p.write_text(text, encoding="utf-8"); return check(p)[0]


def change(n, old, new):
    t = sol(n)
    if old is None: return new
    if t.count(old) != 1: sys.exit(f"測試本身壞了：{n} 裡找不到剛好一處「{old}」")
    return t.replace(old, new)


miss = 0
for name, n, old, new, want in CASES:
    text = change(n, old, new)
    if want is None: text = text.replace("2027-06-30：", "2027-11-30："); want = "晚於 2027-06-30"
    bad = run(text); hit = next((b for b in bad if want in b), None); miss += hit is None
    print(f"  {'變紅' if hit else '漏掉'}  {name}｜{hit or bad}")
print(f"  {len(CASES)} 種弄壞的方式，漏掉 {miss} 種")
print("[已知的盲點] 格式都對、意思是錯的")
for name, n, old, new in BLIND: print(f"  {'照樣 PASS' if not run(change(n, old, new)) else '其實會變紅'}  {name}")
sys.exit(1 if miss else 0)
