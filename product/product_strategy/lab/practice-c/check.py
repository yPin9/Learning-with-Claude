"""檢查體檢報告：原本的數字怎麼來、改用哪一種算法、重算對不對、有沒有寫不能說什麼。投不投都可以通過。
用法：python practice-c/check.py 報告.md [...] [--show]    --show 會印出正確值；有任何一份不通過就 exit 1"""
import re, sys
from pathlib import Path
from methods import DECK, FLAWED, methods

TITLES = {"成長": "1 成長", "留存": "2 客戶留存", "淨留存": "3 淨收入留存", "比值": "4a LTV/CAC", "回本": "4b 回本", "失望": "5 市場契合", "AI": "6 AI 毛利"}
FIELDS = ["簡報寫", "怎麼來的", "判定", "改用", "改寫", "不能說"]; VERDICT = ["站得住", "要補口徑", "算錯"]; STAND = ["繼續談", "有條件繼續", "先不談"]
TAG = r"\[([^\[\]\s]+\.[^\[\]\s]+) ([^\[\]]+)\]"; M = {k: v[0] for k, v in methods().items()}
GIVEN = {"40%", "300元", "2.5%", "3倍", "6個月", "12個月", "24個月"}                   # 業界門檻、對方給的條件、算法名稱裡的期間，不是量出來的數字
NUM = r"\d[\d,.]*\s*(%|％|倍|個月|家|份|萬|元|成(?!長|本|為|立|功))"


def parse(s):
    m = re.fullmatch(r"(-?[\d,.]+)\s*(%|倍|個月|家|份|元)", s.strip()); return (float(m[1].replace(",", "")), m[2]) if m else None


def gap(said, true):
    """容許四捨五入與公式的細小差異。回傳 0＝相符、+1＝偏高、-1＝偏低、None＝單位不對。"""
    if "/" in true: return 0 if re.sub(r"\s", "", said) == true else None
    a, b = parse(said), parse(true)
    if not a or a[1] != b[1]: return None
    tol = {"%": 1, "倍": max(.1, .03 * b[0]), "個月": 1, "元": .01 * b[0]}.get(b[1], 0)
    return 0 if abs(a[0] - b[0]) <= tol + 1e-9 else 1 if a[0] > b[0] else -1


def check(path, show=False):
    bad, note = [], []; err = bad.append; text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if not text.strip(): return ["檔案不存在或是空的"], note, "—"
    part = re.split(r"^## (.+)$", text, flags=re.M); sec = {k.strip(): b for k, b in zip(part[1::2], part[2::2])}
    rows = lambda t: [ln[2:].strip() for ln in sec.get(t, "").splitlines() if ln.startswith("- ") and re.sub(r"^[^：]*：", "", ln[2:]).strip()]
    get = lambda t, n: [x.split("：", 1)[1].strip() for x in rows(t) if x.startswith(n + "：")]
    own = {x.split("＝", 1)[0].strip() for x in get("結論", "自訂算法") if "＝" in x}

    def tags(where, line, quote=""):
        got = []
        for k, v in re.findall(TAG, line):
            if k.startswith("自訂."):
                if k[3:] not in own: err(f"{where}：{k} 沒有在結論寫「自訂算法：{k[3:]}＝…」")
                note.append(f"{k} {v} 沒有重算，請找人看"); got.append(k); continue
            if k not in M: err(f"{where}：沒有「{k}」這個算法，名稱見 methods.py --menu"); continue
            g = gap(v, M[k]); got.append(k)
            if g != 0: err(f"{where}：{k} 重算不是 {v}" + (f"，是 {M[k]}" if show else "" if g is None else "，你的偏" + "低高"[g > 0]))
        for m in re.finditer(NUM, re.sub(TAG, "", line)):
            if (x := re.sub(r"\s", "", m[0]).replace("％", "%")) not in GIVEN and x != quote: err(f"{where}：「{m[0]}」沒有標籤，別人無法重算")
        return got

    for key, title in TITLES.items():
        if title not in sec: err(f"沒有「{title}」這一段"); continue
        f = {n: get(title, n) for n in FIELDS}; miss = [n for n in FIELDS if not f[n]]
        if miss: err(f"{title}：缺 {'、'.join(miss)}"); continue
        if f["簡報寫"][0] != DECK[key]: err(f"{title}：簡報上是 {DECK[key]}，你抄成 {f['簡報寫'][0]}")
        how = tags(f"{title}・怎麼來的", f["怎麼來的"][0]); std = [k for k in how if k in M]
        if not how: err(f"{title}：「怎麼來的」要寫出能重現簡報數字的算法標籤")
        elif std and not any(gap(M[k], DECK[key]) == 0 and k.split(".")[0] == key for k in std): err(f"{title}：你寫的算法重現不出 {DECK[key]}")
        v = f["判定"][0].split("，")[0]
        if v not in VERDICT: err(f"{title}：判定要用 {'、'.join(VERDICT)} 其中一個開頭")
        elif key == "成長" and v == "算錯": err(f"{title}：重算過，這個數字沒有算錯；有保留就寫「要補口徑」")
        elif key != "成長" and v == "站得住": err(f"{title}：這個數字有說得出名字的毛病，再看一次分母是誰")
        use = tags(f"{title}・改用", f["改用"][0]); line = f["改寫"][0]; say = tags(f"{title}・改寫", line)
        if not use: err(f"{title}：「改用」沒有算法標籤")
        if hit := [k for k in use + say if k in FLAWED]: err(f"{title}：{hit[0]} 還是有問題的算法，不能當成改寫後的數字")
        if not [k for k in say if k in use]: err(f"{title}：「改寫」沒有用到「改用」的數字")
        if not any(k.startswith("家數.") for k in say) and not re.search(r"20\d\d", re.sub(TAG, "", line)): err(f"{title}：「改寫」沒有說分母是誰（家數標籤或期間）")
        tags(f"{title}・不能說", f["不能說"][0], DECK[key])
        if len(f["不能說"][0]) < 10: err(f"{title}：「不能說」太短，看不出在擋哪一句話")

    E = "結論"; stand = (get(E, "立場") or ["—"])[0].split("，")[0]
    if stand not in STAND: err(f"結論：立場要用 {'、'.join(STAND)} 其中一個開頭")
    why = tags("結論・理由", " ".join(get(E, "理由")))
    if len({k.split(".")[0] for k in why if k.split(".")[0] in TITLES}) < 2: err("結論：「理由」至少用到兩張投影片的重算數字")
    if any(k in FLAWED for k in why): err("結論：「理由」用了有問題的算法")
    fair = tags("結論・替對方說一句", " ".join(get(E, "替對方說一句")))
    if not fair or any(k in FLAWED for k in fair): err("結論：「替對方說一句」要有一個站得住的數字")
    if len(get(E, "要對方補")) < 2: err("結論：「要對方補」至少兩條")
    turn = get(E, "會改變看法")
    if not turn or not all(re.search(r"如果.*\d.*→", x) for x in turn): err("結論：「會改變看法」要寫成「如果…（有數字）→ …」")
    if (n := len(re.sub(r"\s|" + TAG, "", text))) > 1800: err(f"{n} 字，陳董不會看完（上限 1,800 字，標籤不算）")
    return bad, note, stand


if __name__ == "__main__":
    files = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not files: sys.exit(__doc__)
    fail = 0
    for a in files:
        bad, note, stand = check(Path(a), "--show" in sys.argv); fail += bool(bad)
        print(f"{Path(a).name}（{stand}）：" + (f"FAIL，{len(bad)} 個問題" if bad else "PASS")); [print(f"  ✗ {b}") for b in bad]; [print(f"  ？ {n}") for n in note]
    sys.exit(1 if fail else 0)
