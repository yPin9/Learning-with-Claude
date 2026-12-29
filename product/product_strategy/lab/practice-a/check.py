"""檢查一頁策略：結構、出處、數字能不能重算、有沒有寫放棄誰。選哪一個客群都可以通過。
用法：python practice-a/check.py 檔案.md [檔案.md ...]    有任何一份不通過就 exit 1"""
import csv, re, sys
from datetime import date
from pathlib import Path
HERE = Path(__file__).resolve().parent; LAB = HERE.parent; sys.path[:0] = [str(LAB), str(HERE)]
from pslib import data
from facts import facts

SEG, FACT = data.SEGMENTS, facts()
SECTIONS = {"診斷": ["困難", "為什麼一直沒處理", "證據", "解釋不了", "如果我錯了"], "目標區隔": ["選擇", "最在意的客戶", "不是誰"], "對手": ["最常見的選項", "我們贏", "我們輸"],
            "定位": ["一句話", "獨有能力", "價值", "市場類別"], "反對的證據": [], "放棄": ["最失望的人"], "回來的條件": [], "不知道的": []}
WHO = dict(V01="單店", V02="單店", V03="連鎖", V04="連鎖", V05="診所", V06="診所", V07="多店", V08="連鎖", V09="日本", V10="夥伴", N01="診所", N02="多店", N03="連鎖")
PEOPLE = ["若寧", "柏彥", "佩珊", "家瑋", "曉蓉", "子晴", "冠宇", "宜庭"]
NOW = ["試算表", "群組", "紙本", "不換"]; START, FIRST, END = date(2027, 1, 12), date(2027, 6, 30), date(2027, 12, 31)
VOICE, v = {}, ""
for f in (data.DATA / "voices.md", HERE / "interviews_new.md"):
    for ln in f.read_text(encoding="utf-8").splitlines():
        if m := re.match(r"## ([VN]\d+)", ln): v = m[1]
        elif m := re.match(r"\s+- (A\d+)：(.+)", ln): VOICE[f"{v}-{m[1]}"] = m[2]
CAN = {}
for f in (LAB / "ch07" / "capabilities.csv", HERE / "capabilities_new.csv"):                      # 後面的新證據蓋過前面的
    for r in csv.DictReader(open(f, encoding="utf-8")): CAN[r["id"], r["alternative"]] = r["can"], r["source"]
CUT = r"(不到|少於|低於|超過|至少|多於|高於|沒有比).{0,14}\d|\d[^，。]{0,6}(以上|以下)"             # 門檻：比較的字加上數字；「打 20 通」不算
SRC, TAG = r"\b([VN]\d{2}-A\d+)\b", r"\[([^\[\]\s]+\.[^\[\]\s]+) ([^\[\]]+)\]"


def check(path):
    bad = []; err = bad.append
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if not text.strip(): return ["檔案不存在或是空的"], "—"
    part = re.split(r"^## (.+)$", text, flags=re.M); sec = {k.strip(): b for k, b in zip(part[1::2], part[2::2])}
    items = {k: [ln[2:].strip() for ln in sec.get(k, "").splitlines() if ln.startswith("- ") and re.sub(r"^[^：]*：", "", ln[2:]).strip()] for k in SECTIONS}
    field = lambda s, name: [x.split("：", 1)[1] for x in items[s] if x.startswith(name + "：")]
    for s, names in SECTIONS.items():
        if not items[s]: err(f"「{s}」是空的"); continue
        for n in names:
            if not field(s, n): err(f"「{s}」缺「{n}」")
    pick = next((x for x in field("目標區隔", "選擇") if x in SEG), "")
    if not pick: return bad + ["「選擇」要剛好是單店、多店、連鎖、診所其中一個"], "—"

    # 出處、引文、數字：每一行都查
    for s in SECTIONS:
        for x in items[s]:
            src = re.findall(SRC, x)
            bad += [f"{s}：出處 {i} 不存在" for i in src if i not in VOICE]
            for q in re.findall(r"「([^」]+)」", x):
                if not any(q in VOICE.get(i, "") for i in src): err(f"{s}：引文「{q}」不在同一行寫的出處裡")
            for k, val in re.findall(TAG, x):
                if k not in FACT: err(f"{s}：沒有「{k}」這個數字，請從 facts.py 複製")
                elif FACT[k] != val: err(f"{s}：{k} 重算是 {FACT[k]}，稿子寫 {val}")
            free = s == "回來的條件" or x.startswith("如果我錯了") or s == "不知道的"                 # 門檻是自己訂的，不必重算
            if not free and (m := re.search(r"\d[\d,.]*\s*(%|％|家|萬|元|通|筆|倍|成)", re.sub(TAG, "", x))): err(f"{s}：「{m[0]}」沒有標籤，別人無法重算")
    if "[名單.願意談 " in text and not ("[名單.介紹來願意談 " in text and "[名單.名冊來願意談 " in text): err("名單：只寫合計的願意談，沒有分開介紹來的和名冊來的")

    proof = " ".join(field("診斷", "證據"))
    if len(re.findall(TAG, proof)) < 2 or not re.search(SRC, proof): err("診斷：「證據」至少兩個數字標籤加一則訪談")
    if re.search(r"缺(少|乏)?.{0,6}(版|功能|系統|模組)|還沒有做", " ".join(field("診斷", "困難"))): err("診斷：「困難」寫成了缺少某個解法")
    if field("診斷", "如果我錯了") and not re.search(CUT, field("診斷", "如果我錯了")[0]): err("診斷：「如果我錯了」沒有數字門檻")
    if len(field("目標區隔", "不是誰")) < 2: err("目標區隔：「不是誰」少於兩條")
    care = " ".join(field("目標區隔", "最在意的客戶")); who = {WHO[i[:3]] for i in re.findall(SRC, care) if i[:3] in WHO}
    if pick not in who: err(f"目標區隔：「最在意的客戶」沒有任何一位{pick}說過，引用的是{'、'.join(sorted(who)) or '沒有出處'}")

    rival = " ".join(field("對手", "最常見的選項")); alts = [a for a in ("試算表＋群組", "人資套裝甲", "排班工具乙", "POS 內建丙") if a in rival]
    if not alts: err("對手：「最常見的選項」要指名客戶會改用的東西，例如試算表＋群組、排班工具乙")
    if not any(w in rival for w in NOW): err("對手：沒有把客戶現在的做法（試算表、群組、紙本、不換）列進來")
    bad += [f"對手：「{k}」沒有出處" for k in ("我們贏", "我們輸") if field("對手", k) and not re.search(SRC, " ".join(field("對手", k)))]
    only = " ".join(field("定位", "獨有能力")); caps = re.findall(r"\bC\d\b", only)
    if field("定位", "獨有能力") and not caps: err("定位：「獨有能力」沒有對到能力表的 C 編號")
    for c in caps:
        if (c, "晴班") not in CAN: err(f"定位：能力表沒有 {c}"); continue
        if CAN[c, "晴班"][0] == "做不到" and "要先做" not in only: err(f"定位：{c} 我們現在做不到，沒有寫「要先做」")
        for a in alts:
            got, src = CAN.get((c, a), ("不知道", ""))
            if got == "做得到": err(f"定位：{c} 不是獨有，{src} 說{a}也做得到")
            elif got == "不知道" and "待查" not in only: err(f"定位：{c} 沒有問過{a}，要寫「待查」")
    if len(items["反對的證據"]) < 2 or not all(re.search(SRC, x) or re.search(TAG, x) for x in items["反對的證據"]): err("反對的證據：至少兩條，每條都要有出處或數字標籤")

    for s in SEG:
        line = field("放棄", s)
        if s == pick:
            if line: err(f"放棄：{s}是你選的，不會同時放棄")
        elif not line: err(f"放棄：沒有交代{s}")
        elif not re.search(rf"\[{s}\.(現有家數|月費合計|占收入) ", line[0]): err(f"放棄：{s}沒有寫出現在有幾家、付多少錢")
        elif re.search(r"兼顧|暫不考慮|之後再|都會照顧", line[0]) or len(re.sub(TAG, "", line[0])) < 12: err(f"放棄：{s}沒有說清楚今年不做什麼")
    if not any(p in " ".join(field("放棄", "最失望的人")) for p in PEOPLE): err("放棄：「最失望的人」要寫名字")

    when, acts, back = [], set(), False
    for x in items["回來的條件"]:
        m = re.match(r"(\d{4})-(\d\d)-(\d\d)：如果(.+?)→(.+)", x)
        try: d = date(*map(int, m.groups()[:3]))
        except (AttributeError, ValueError): err(f"回來的條件：格式要是「日期：如果… → …」：{x[:16]}…"); continue
        when.append(d); acts.add(m[5].strip()); back |= any(s in m[5] for s in SEG if s != pick)
        if not START < d <= END: err(f"回來的條件：{d} 不在 2027-01-13 到 2027-12-31 之間")
        if not re.search(CUT, m[4]): err(f"回來的條件：{d} 沒有數字門檻，到時候看不出過或不過")
        if re.search(r"視情況|持續觀察|再評估|滾動", x): err(f"回來的條件：{d} 用了看不出結果的說法")
    if len(when) < 2 or len(acts) < len(when): err("回來的條件：至少兩條，而且導向不同的行動")
    if when and min(when) > FIRST: err("回來的條件：第一次檢查晚於 2027-06-30，現金撐不了那麼久")
    if when and not back: err("回來的條件：沒有任何一條會改選別的客群")
    if items["不知道的"] and not all("→" in x for x in items["不知道的"]): err("不知道的：每一條都要寫「→ 怎麼知道」")
    if (n := len(re.sub(r"\s|" + TAG, "", text))) > 1200: err(f"{n} 字，超過一頁（1,200 字，標籤不算）")
    return bad, pick


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    fail = 0
    for a in sys.argv[1:]:
        bad, pick = check(Path(a)); fail += bool(bad)
        print(f"{Path(a).name}（{pick}）：" + (f"FAIL，{len(bad)} 個問題" if bad else "PASS")); [print(f"  ✗ {b}") for b in bad]
    sys.exit(1 if fail else 0)
