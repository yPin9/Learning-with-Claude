"""檢查去留計畫：數字重算、不知道的有沒有裝作知道、日期順序、給客戶的信。留下、下架、轉內含都可以通過。
用法：python practice-e/check.py 計畫.md [...] [--show]    --show 會印出正確值；有任何一份不通過就 exit 1"""
import re, sys
from datetime import date
from pathlib import Path
from facts import W, facts, refund, show

SEC = ["1 決定", "2 損益", "3 情境", "4 還不知道的", "5 日期", "6 給客戶的信"]; WAY = ["留下", "下架", "轉內含"]
TAG = r"\[([^\[\]\s]+\.[^\[\]\s]+) ([^\[\]]+)\]"; NUM = r"\d[\d,.]*\s*(%|％|倍|萬|家|店|個月|元)"; GIVEN = {"300元", "100元", "12個月"}
PLAN = {"留下": ["內部先說", "對外公告", "檢查日"], "下架": ["內部先說", "對外公告", "停止新購", "停止打卡", "匯出截止", "刪除紀錄"], "轉內含": ["內部先說", "對外公告", "新價生效"]}
MUST = {"留下": ["店數.養得起一人", "店數.養得起現在的人"], "下架": ["退款.年繳", "客戶.占公司月費"], "轉內含": ["內含.多付", "內含.走幾家就白做"]}      # 每個方向最容易漏掉的帳，留下的二選一
NOTICE = {"下架": ("停止打卡", 60), "轉內含": ("新價生效", 60)}; EXPORT = 30                    # 示範天數，不是法定天數
BAD = {r"提供更好的服務|敬請見諒|造成不便": "是套話", r"保證(合規|合法|通過)|免罰|不會被罰|符合勞基法": "替客戶保證了法律結果", r"虧損|賠錢|貢獻|分攤|停損": "把內部的帳寫給客戶看"}
D = r"(\d{4}-\d\d-\d\d)"; N = r"(\d|[一二三四五六七八九]成|一半)"; IDK = r"不知道|不明|沒有紀錄|沒有資料"; day = lambda s: date.fromisoformat(s)


def near(said, v, u):
    m = re.fullmatch(r"([+\-−]?[\d,.]+)\s*(%|萬|店|家|元)", said.strip())
    if not m or m[2] != u: return False
    x = float(m[1].replace("−", "-").replace(",", "")); return abs(x - v) <= {"萬": max(.51, .01 * abs(v)), "%": 1, "店": 1, "家": .5, "元": 1}[u] + 1e-9


def check(path, view=False):
    bad = []; err = bad.append; text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if not text.strip(): return ["檔案不存在或是空的"], "—"
    part = re.split(r"^## (.+)$", text, flags=re.M); sec = {k.strip(): b for k, b in zip(part[1::2], part[2::2])}
    if miss := [s for s in SEC if s not in sec]: return [f"沒有「{s}」這一段" for s in miss], "—"
    rows = lambda s: [x[2:].strip() for x in sec[s].splitlines() if x.startswith("- ")]
    get = lambda s, n: [x.split("：", 1)[1].strip() for x in rows(s) if x.startswith(n + "：") and x.split("：", 1)[1].strip()]
    way = (get(SEC[0], "方向") or ["—"])[0]
    if way not in WAY: return [f"方向要寫{'、'.join(WAY)}其中一個"], "—"
    when = {}
    for n in PLAN[way]:
        try: when[n] = day(re.match(D, (get(SEC[4], n) or [""])[0])[1])
        except (TypeError, ValueError): err(f"日期：沒有「{n}」，或不是 YYYY-MM-DD")

    F = facts(); body = "\n".join(sec[s] for s in SEC[:5]); own = {x.split("＝", 1)[0].strip() for x in get(SEC[1], "自訂算法") if "＝" in x}; used = {k for k, _ in re.findall(TAG, body)}
    for k, said in re.findall(TAG, body):
        if k.startswith("自訂."):
            if k[3:] not in own: err(f"{k} 沒有在損益那一段寫「自訂算法：{k[3:]}＝…」")
            continue
        if k == "退款.年繳":
            if way != "下架": err("只有下架才會有退款"); continue
            if "對外公告" not in when or "停止打卡" not in when or when["停止打卡"] < when["對外公告"]: continue
            v, u, sign = refund(str(when["對外公告"])[:7], str(when["停止打卡"])[:7]) / W, "萬", False
        elif k in F: v, u, _, sign = F[k]
        else: err(f"沒有「{k}」這個事實，名稱見 facts.py --menu"); continue
        if not near(said, v, u): err(f"{k} 重算不是 {said}" + (f"，是 {show(v, u, sign)}" if view else ""))
    loose = re.sub(r"如果[^→\n]*→|^- 自訂算法：.*$", "", re.sub(TAG, "", body), flags=re.M)                              # 「如果…→」裡是你自己訂的門檻，不用標籤
    for m in re.finditer(NUM, loose):
        if re.sub(r"\s", "", m[0]) not in GIVEN: err(f"「{m[0]}」沒有標籤，別人無法重算")
    for x in body.splitlines():
        if re.search(r"\[用量\.2025年", x) and not re.search(IDK, x): err(f"引用了 2025 年的店數，卻沒有說原因不明：{x[:24]}…")

    for n in ("一句話", "理由", "放棄什麼"):
        if not get(SEC[0], n): err(f"決定：缺「{n}」")
    why = " ".join(get(SEC[0], "理由"))
    if re.search(r"\[損益\.按", why): err("理由用了分攤後的損益。分攤來的錢，關掉以後還在")
    if not re.search(r"\[(關掉|縮成一人|情境|內含|店數|客戶|自訂)\.", why): err("理由裡沒有任何一個「做了之後會變多少」的數字")
    turn = get(SEC[0], "會改變決定")
    if not turn or not all(re.search(r"如果.*" + N + r".*→\s*\S", x) for x in turn): err("「會改變決定」要寫成「如果…（有數字）→ …」")
    for k in ("損益.貢獻", "損益.按收入分攤", "損益.按人力分攤"):
        if k not in used: err(f"損益：三種算法少了 {k}")
    if not any(k.startswith(("關掉.", "縮成一人.")) for k in used): err("損益：沒有算人空出來之後，公司真的少付多少")
    if not any(re.search(r"\d{4}-\d\d-\d\d|沒有人空出來", x) for x in get(SEC[1], "空出來的人")): err("損益：「空出來的人」要寫誰去做什麼、哪天開始；沒有就寫「沒有人空出來」")
    sc = [x for x in rows(SEC[2]) if "→" in x]; names = {k.split("・")[0] for x in sc for k, _ in re.findall(TAG, x) if k.startswith(("情境.", "自訂."))}
    if len(sc) < 3 or len(names) < 3: err("情境：至少三種不同的情境，每一種都要有標籤和「→ 做什麼」")
    if "情境.續約時拿掉" not in names and not any(n.startswith("自訂.") for n in names): err("情境：沒有一種是店數變少的")
    if not any(k in used for k in MUST[way]) if way == "留下" else not all(k in used for k in MUST[way]): err(f"{way}：帳還沒算完，要用到 {'、'.join(MUST[way])}" + ("其中一個" if way == "留下" else ""))

    known = []
    for n in ("差距原因", "現在有沒有在用"):
        x = " ".join(get(SEC[3], n)); d = re.search(D, x)
        if not re.search(IDK, x): err(f"還不知道的：「{n}」要先承認現在不知道")
        elif not d or not re.search(r"如果.+→\s*\S", x): err(f"還不知道的：「{n}」要寫誰去查、哪一天知道、如果查到什麼 → 計畫怎麼改")
        else: known.append(day(d[1]))
    if known and "對外公告" in when and max(known) > when["對外公告"]: err("公告都寄出去了，才知道客戶有沒有在用")
    seq = [n for n in PLAN[way] if n in when]
    for a, b in zip(seq, seq[1:]):
        if when[a] >= when[b]: err(f"日期：「{a}」要早於「{b}」")
    if way in NOTICE and {"對外公告", NOTICE[way][0]} <= set(when) and (n := (when[NOTICE[way][0]] - when["對外公告"]).days) < NOTICE[way][1]: err(f"日期：公告到{NOTICE[way][0]}只有 {n} 天，少於 {NOTICE[way][1]} 天")
    if {"停止打卡", "匯出截止"} <= set(when) and 0 < (n := (when["匯出截止"] - when["停止打卡"]).days) < EXPORT: err(f"日期：停止打卡後只有 {n} 天可以匯出，少於 {EXPORT} 天")
    if way == "留下" and not any(re.search(D + r".*如果.*\d.*→\s*\S", x) for x in get(SEC[4], "停損")): err("留下也要有停損：「- 停損：哪一天看，如果…（有數字）→ …」")

    letter = sec[SEC[5]].strip(); told = [n for n in PLAN[way] if n not in ("內部先說", "檢查日", "刪除紀錄", "對外公告")]
    if len(re.sub(r"\s", "", letter)) < 80: err("信：太短，客戶看不出自己會怎樣")
    for n in told:
        if n in when and str(when[n]) not in letter: err(f"信：沒有寫「{n}」的日期 {when[n]}")
    dates = {str(d) for d in when.values()}
    for d in set(re.findall(D, letter)) - dates: err(f"信：{d} 不在日期那一段，兩邊對不起來")
    named = {(int(m), int(d)) for m, d in re.findall(r"\d{4}-(\d\d)-(\d\d)", sec[SEC[4]])}
    for m, d in re.findall(r"(\d+) ?月 ?(\d+) ?日", letter):
        if (int(m), int(d)) not in named: err(f"信：{m} 月 {d} 日不在日期那一段，兩邊對不起來")
    if "內部先說" in when and str(when["內部先說"]) in letter: err("信：把內部日期寫給客戶了")
    if re.search(TAG, letter): err("信：標籤是給內部看的，不要寄出去")
    for p, why_ in BAD.items():
        if m := re.search(p, letter): err(f"信：「{m[0]}」{why_}")
    need = {"聯絡方式": r"聯絡[^\n]*\d{2,4}-\d{3,}", "原因": r"原因[：:].{8,}"} | {
        "下架": {"出勤紀錄要保存五年": r"五年|5 年", "怎麼匯出": r"匯出", "怎麼退款": r"退", "接下來可以用什麼": r"接下來可以[：:].{8,}"},
        "轉內含": {"每店多付多少元": r"每店[^\n]*\d+ 元", "不想要的人怎麼辦": r"不(想|需)要|不用出勤"}, "留下": {"什麼不變": r"不變", "請客戶做什麼": r"請"}}[way]
    for n, p in need.items():
        if not re.search(p, letter): err(f"信：沒有寫{n}")
    if (n := len(re.sub(r"\s|" + TAG, "", body))) > 1600: err(f"信以外有 {n} 字，超過 1,600 字")
    return bad, way


if __name__ == "__main__":
    files = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not files: sys.exit(__doc__)
    fail = 0
    for a in files:
        bad, way = check(Path(a), "--show" in sys.argv); fail += bool(bad)
        print(f"{Path(a).name}（{way}）：" + (f"FAIL，{len(bad)} 個問題" if bad else "PASS")); [print(f"  ✗ {b}") for b in bad]
        for k, v in sorted(set(re.findall(r"\[(自訂\.\S+) ([^\]]+)\]", Path(a).read_text(encoding="utf-8")))) if Path(a).is_file() else []: print(f"  ？ {k} {v} 沒有重算，請找人看")
    sys.exit(1 if fail else 0)
