"""檢查一份事故檢討的寫法：怪人、單一原因、沒有數字、反事實句、行動項缺負責人或日期。

uv run python -m ch18.lint_postmortem                草稿、改寫版，以及故意為難它的句子
uv run python -m ch18.lint_postmortem 我的檢討.md     0 沒有找到問題、1 有問題、2 讀不到或不是檢討
它只看寫法。通過不代表內容是真的，也不代表學到了東西。
"""
import re
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
NAMES = "冠宇|詠晴|立安|佩珊|品妍|雅筑|宗翰|思妤"
WHO = NAMES + "|值班人員|值班的人|設定的人|工程師|同仁|負責人|人員"
FAULT = "沒有注意|沒注意|不小心|疏忽|粗心|忘記|忘了|經驗不足|沒有仔細|不夠仔細|不熟|誤判|判斷錯誤|太慢|大意"
IF_ONLY = "應該要|應該更|應該早|早知道|如果當時|要是當時|本來可以|沒有及時|未能及時"
VAGUE_IMPACT = "一陣子|部分|少數|有些|若干|輕微"
VAGUE_ACTION = "注意|小心|留意|加強|研究|考慮|評估|檢討|宣導|優化"
NOBODY = "全體|大家|團隊|相關|待定|?"
NEED = {"影響": "影響", "時間軸": "時間軸|經過", "促成因素": "促成因素", "運氣好的地方": "運氣", "還不知道的事": "還不知道|查不到",
        "行動項": "行動項"}


def sections(text):
    """標題可以是 ## 影響 或 **影響**：。回傳 [(標題, 內容)]。"""
    parts = re.split(r"^(?:#{1,4}[ \t]+|\*\*)([^*#\n：:]+)(?:\*\*)?[：:]?", text, flags=re.M)
    return [(t.strip(), b.lstrip("*：: ")) for t, b in zip(parts[1::2], parts[2::2])]


def bullets(body):
    return re.findall(r"^[-*][ \t]+(.+)$", body, re.M)


def sentences(text):
    return [s.strip(" -*#|\n") for s in re.split(r"[。；？\n]", text) if s.strip(" -*#|\n")]


def style(s):
    """一句話的寫法問題。"""
    s, out = s.replace("**", ""), []
    if (m := re.search(FAULT, s)) and (re.search(WHO, s) or re.match("因為", s)):
        out.append(("怪人", f"「{s[:26]}」停在人的缺點（{m.group()}）；改問當時看到什麼"))
    elif m := re.search(r"(?:以後|今後|下次|更|多)(?:要|再)?(?:更|多)?(?:注意|小心|留意)", s):
        out.append(("怪人", f"「{s[:26]}」要人下次更小心（{m.group()}）；改成系統擋得住"))
    if m := re.search(IF_ONLY, s):
        out.append(("反事實", f"「{s[:26]}」在寫沒有發生的事（{m.group()}）"))
    return out


def action(line):
    f = [x.strip() for x in line.split("｜")]
    if len(f) != 5:
        return [("行動項", f"「{line[:18]}」要有五格：種類｜做什麼｜負責人｜日期｜怎樣算做完")]
    kind, what, who, due, done = f
    out = []
    if kind not in ("防止", "偵測", "止血"):
        out.append(("行動項", f"「{what[:14]}」的種類要是防止、偵測、止血，現在是「{kind}」"))
    if not who or who in NOBODY.split("|") or re.search("全體|大家|、", who):
        out.append(("行動項", f"「{what[:14]}」沒有唯一的負責人：「{who}」"))
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", due):
        out.append(("行動項", f"「{what[:14]}」沒有日期：「{due}」"))
    if len(done) < 6 or re.search(VAGUE_ACTION, done):
        out.append(("行動項", f"「{what[:14]}」看不出怎樣算做完"))
    return out


def lint(text):
    sec = sections(text)
    if len(sec) < 2:
        raise ValueError("找不到段落標題，這不像一份檢討")
    get = lambda pat: next((b for t, b in sec if re.search(pat, t)), None)
    out = [("缺段落", name) for name, pat in NEED.items() if not (get(pat) or "").strip()]
    if any("根本原因" in t for t, _ in sec):
        out.append(("單一原因", "標題叫「根本原因」：只留一個答案的位置，其他的就沒有地方寫"))
    if (c := get("促成因素")) is not None and len(bullets(c)) < 3:
        out.append(("單一原因", f"促成因素只有 {len(bullets(c))} 項"))
    if imp := get("影響"):
        if len(re.findall(r"\d[\d,.]*", imp)) < 3:
            out.append(("沒有數字", "影響要寫得出多少次、多久、多少錢，至少三個數字"))
        for s in sentences(imp):
            if (m := re.search(VAGUE_IMPACT, s)) and not re.search(r"\d", s):
                out.append(("沒有數字", f"「{s[:26]}」的「{m.group()}」是多少？"))
    if (t := get(NEED["時間軸"])) and len(set(re.findall(r"\b\d\d:\d\d", t))) < 5:
        out.append(("沒有數字", "時間軸不到五個時刻，中間那段發生什麼看不出來"))
    for s in sentences(text):
        out += style(s)
    acts = bullets(get("行動項") or "")
    for a in acts:
        out += action(a)
    return out


HARD = [  # (人工判斷可不可以, 句子)
    (True, "冠宇 12:41 去看了隊伍，發現有三十幾萬筆"),
    (True, "值班的人從 12:12 到 12:26 只有一個人"),
    (True, "通知信被信箱擋掉，所以值班的人看不到備份失敗"),
    (True, "告警太慢，值班的人 12:09 才收到"),
    (False, "冠宇以後排程要多注意"),
    (False, "訂單服務在缺乏專業判斷的情況下遭到重啟"),
    (False, "平台組對本次事件深感遺憾，已進行內部教育訓練"),
    (False, "此變更未經佩珊同意即上線"),
]


def show(name, text):
    got = lint(text)
    print(f"[{name}] {len(got)} 個問題")
    for k, m in got:
        print(f"  {k}　{m}")


def main(argv):
    if argv:
        try:
            got = lint(Path(argv[0]).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"沒有檢查：{e}")
            return 2
        print("\n".join(f"{k}　{m}" for k, m in got) or "沒有找到寫法上的問題（內容是否屬實，要由人看）")
        return 1 if got else 0
    show("草稿 draft.md", (LAB / "data/inc25/draft.md").read_text(encoding="utf-8"))
    show("改寫版 rewrite.md", (LAB / "ch18/rewrite.md").read_text(encoding="utf-8"))
    print("[故意為難它] 人工判斷／程式判斷")
    wrong = 0
    for ok, s in HARD:
        said = not style(s)
        wrong += ok != said
        print(f"  {'一致' if ok == said else '誤判'}　人工 {'可以' if ok else '不行'}／程式 {'可以' if said else '不行'}　{s}")
    print(f"  {len(HARD)} 句裡誤判 {wrong} 句")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
