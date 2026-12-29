"""檢查定價提案：欄位、數字能不能重算、有沒有交代舊客戶與停損。漲多少、漲不漲、漲誰，都可以通過。
用法：python practice-b/check.py 提案.md [提案.md ...]    ✗ 會讓它不通過，· 只是提醒"""
import re, sys
from datetime import date
from functools import lru_cache
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE.parent), str(HERE)]
from pslib import data
from facts import facts
from impact import LIST, base, after, impact, plan

NEED = {"牌價": ["單位", *LIST, "新客生效日", "為什麼"], "折扣": ["業務自決", "主管上限"], "舊客戶": ["做法"], "假設": ["從哪裡來"], "影響": [], "證據": [], "反對的證據": [], "停損": [], "回信": ["給佩珊", "給柏彥"], "不知道的": []}
CUT = r"(不到|少於|低於|超過|至少|多於|高於).{0,14}\d|\d[^，。]{0,6}(以上|以下)"
SRC, TAG = r"\b(V\d{2}-A\d+)\b", r"\[([^\[\]\s]+\.[^\[\]\s]+) ([^\[\]]+)\]"
NUM = r"\d[\d,.]*\s*(?:%|％|家|萬|通|筆|倍|成)"; NO = r"不用|不採用|不能|不是|不該|沒有人|不拿"
squash = lambda x: re.sub(r"[\s,]", "", x).replace("％", "%")


@lru_cache
def known():
    voice, v = {}, ""
    for ln in (data.DATA / "voices.md").read_text(encoding="utf-8").splitlines():
        if m := re.match(r"## (V\d+)", ln): v = m[1]
        elif m := re.match(r"\s+- (A\d+)：(.+)", ln): voice[f"{v}-{m[1]}"] = m[2]
    return facts(), voice, {squash(x) for x in re.findall(NUM, (HERE / "letter.md").read_text(encoding="utf-8"))}


def check(path):
    """回傳 (不通過的理由, 提醒)。"""
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if not text.strip(): return ["檔案不存在或是空的"], []
    bad, tip = [], []; err = bad.append; FACT, voice, letter = known()
    part = re.split(r"^## (.+)$", text, flags=re.M); sec = {k.strip(): b for k, b in zip(part[1::2], part[2::2])}
    items = {k: [ln[2:].strip() for ln in sec.get(k, "").splitlines() if ln.startswith("- ") and re.sub(r"^[^：]*：", "", ln[2:]).strip()] for k in NEED}
    get = lambda s, k: next((x.split("：", 1)[1].strip() for x in items[s] if x.startswith(k + "：")), "")
    for s, names in NEED.items():
        if not items[s]: err(f"「{s}」是空的" + ("：現在的 954 家怎麼辦，一個字都沒有" if s == "舊客戶" else "")); continue
        bad += [f"「{s}」缺「{n}」" for n in names if not get(s, n)]
    try: r = plan(text); mine = impact(r)
    except ValueError as e: err(f"算不出影響：{e}"); r, mine = None, {}

    # 每一個數字、每一句引文都要查得到
    own = {squash(x) for s in ("牌價", "折扣", "舊客戶", "假設") for k in items[s] if not k.startswith(("為什麼", "從哪裡來")) for x in re.findall(NUM, k)}
    if r: own |= {f"{abs(r['price'][k] / LIST[k] - 1):.0%}" for k in LIST} if r["unit"] == "店" else set()
    for s in NEED:
        for x in items[s]:
            for k, val in re.findall(TAG, x):
                real = {**FACT, **mine}.get(k)
                if real is None and r: err(f"{s}：沒有「{k}」這個數字，請從 facts.py 或 impact.py 複製")
                elif real is not None and real != val: err(f"{s}：{k} 重算是 {real}，提案寫 {val}")
            for q in re.findall(r"「([^」]+)」", x):
                if (src := re.findall(SRC, x)) and not any(q in voice.get(i, "") for i in src): err(f"{s}：引文「{q}」不在同一行寫的出處裡")
            bad += [f"{s}：出處 {i} 不存在" for i in re.findall(SRC, x) if i not in voice]
            if s in ("影響", "證據", "反對的證據", "回信") or x.startswith("為什麼"):
                for n in re.findall(NUM, re.sub(TAG, "", x)):
                    if squash(n) not in own | letter: err(f"{s}：「{n}」沒有標籤，別人無法重算")
            if re.search(r"\[(四問|取捨)\.合在一起|\b935\b", x) and not re.match("|".join(LIST), x) and not re.search(NO, x): err(f"{s}：把四群合在一起的數字當成證據，沒有一群客戶是這個數字")
    for s in data.SEGMENTS:
        a, b = f"[四問.{s}窄範圍 " in text, f"[四問.{s}原始範圍 " in text
        if a != b: err(f"證據：{s}只寫了「可接受範圍」的一種定義，另一種也要寫")

    proof = " ".join(items["證據"]); kind = {k.split(".")[0] for k, _ in re.findall(TAG, proof)}
    for name, any_of in (("問卷或取捨題", {"四問", "取捨"}), ("報價紀錄或商機", {"報價", "商機"}), ("帳單", {"帳單"})):
        if items["證據"] and not kind & any_of: err(f"證據：沒有用到{name}")
    if len(items["反對的證據"]) < 2 or not all(re.search(SRC, x) or re.search(TAG, x) for x in items["反對的證據"]): err("反對的證據：至少兩條，每條都要有出處或標籤")
    for who in ("給佩珊", "給柏彥"):
        if get("回信", who) and not re.search(TAG, get("回信", who)): err(f"回信：{who}的那一段沒有任何一個數字")
    if items["不知道的"] and not all("→" in x for x in items["不知道的"]): err("不知道的：每一條都要寫「→ 怎麼知道」")
    if items["假設"] and not re.search(r"假設|猜|沒有(資料|紀錄|漲過)|不知道", get("假設", "從哪裡來")): err("假設：離開與少簽的比例沒有歷史資料，要寫明是假設")

    stop, acts = [], set()
    for x in items["停損"]:
        m = re.match(r"(\d{4}-\d\d-\d\d)：如果(.+?)→(.+)", x)
        try: d = date.fromisoformat(m[1])
        except (TypeError, ValueError): err(f"停損：格式要是「日期：如果… → …」：{x[:16]}…"); continue
        stop.append((d, m[2])); acts.add(m[3].strip())
        if not date(2027, 1, 12) < d <= date(2028, 1, 31): err(f"停損：{d} 不在這十二個月裡")
        if not re.search(CUT, m[2]): err(f"停損：{d} 沒有數字門檻，到時候看不出過或不過")
        if re.search(r"視情況|持續觀察|再評估|滾動", x): err(f"停損：{d} 用了看不出結果的說法")
    if items["停損"] and (len(stop) < 2 or len(acts) < len(stop)): err("停損：至少兩條，而且導向不同的行動")
    if stop and min(stop)[0] > date(2027, 9, 30): err("停損：第一次檢查晚於 2027-09-30，現金撐不了那麼久")

    if r:
        L, n, *_ = base(); old, new = after(r); up = {s: (old > L.mrr + 1)[L.segment == s].any() for s in data.SEGMENTS}; dear = {s: f"新客.{s}漲幅" in mine and "+" in mine[f"新客.{s}漲幅"] for s in data.SEGMENTS}
        need = ["影響.好", "影響.中", "影響.壞", "跑道.中", "跑道.壞", *[f"舊客.{s}打平" for s in data.SEGMENTS if f"舊客.{s}打平" in mine]]
        bad += [f"影響：沒有寫 {k}，用 impact.py 算" for k in need if f"[{k} " not in " ".join(items["影響"])]
        for s in data.SEGMENTS:
            for what, x, on in (("離開", r["leave"][s], up[s]), ("少簽", r["fewer"][s], dear[s])):
                if x != sorted(x): err(f"假設：{s}的{what}，好、中、壞的順序反了")
                if on and x[2] <= 0: err(f"假設：{s}漲價，最壞的情況竟然沒有人{what}")
        if r["self"] > r["boss"]: err("折扣：業務自己能給的，比主管還多")
        if r["boss"] > 0 and not (get("折扣", "換什麼") and get("折扣", "最長")): err("折扣：可以打折，卻沒寫換到什麼、最長多久")
        if r["how"] != "永久保留":
            if not get("舊客戶", "年約"): err("舊客戶：沒有寫年約還沒到期的人怎麼辦")
            if r["tell"] >= r["old"]: err("舊客戶：通知日不在生效日之前")
            elif (gap := (r["old"] - r["tell"]).days) < 60 and any(up.values()): tip.append(f"通知離生效 {gap} 天。Ch 14 的示範是 60 天，那是選擇，不是規定")
            if up["連鎖"] and "AI" not in sec.get("舊客戶", ""): err("舊客戶：連鎖 5 月 1 日已經要開始付 AI 加購，沒寫兩張漲價信怎麼錯開")
            if any(up.values()) and stop and max(stop)[0] <= r["old"]: err("停損：全部的檢查日都在舊客戶看到新價之前")
        if (any(up.values()) or any(dear.values())) and not any(re.search(r"離開|走|流失|解約|成交|勝率|新客|新簽", c) for _, c in stop): err("停損：漲了價，卻沒有一條在看客戶的反應")
        tip += [f"{k} 定在 935 元。如果理由是問卷首頁那個數字，換一個理由" for k, v in r["price"].items() if v == 935]
        safe = [s for s in data.SEGMENTS if f"舊客.{s}打平" in mine and r["leave"][s][2] * 100 < float(mine[f"舊客.{s}打平"][:-1])]
        if safe: tip.append(f"{'、'.join(safe)}連最壞的情況都沒走到打平點，確定夠壞嗎")
    if (n := len(re.sub(r"\s|" + TAG, "", text))) > 1600: err(f"{n} 字，超過 1,600 字（標籤不算）")
    return bad, tip


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    fail = 0
    for a in sys.argv[1:]:
        bad, tip = check(Path(a)); fail += bool(bad)
        print(f"{Path(a).name}：" + (f"FAIL，{len(bad)} 個問題" if bad else "PASS")); [print(f"  ✗ {b}") for b in bad]; [print(f"  · {t}") for t in tip]
    sys.exit(1 if fail else 0)
