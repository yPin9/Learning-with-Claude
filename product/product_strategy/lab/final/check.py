"""檢查策略包：六份文件的編號、金額、人週、日期說同一個故事，而且每一份都看得到放棄了什麼。
選哪一條路都可以通過。用法：python final/check.py 資料夾 [資料夾 ...]    ✗ 不通過，· 只是提醒
它看不出策略好不好；final/hollow/ 是一份全部通過的爛策略。"""
import re, sys
from datetime import date
from pathlib import Path
from world import BUDGET, CAP, CARE, END, LOST, MOVE_FROM, SLOW, SEG, cash, chance, commits, items, metrics, moved, rest, simulate
from package import CASES, DAY, FILES, ID, Package, money
from facts import UNIT, fact, show
import check_board as board                                    # Ch 38 的檢查器，下面多餵給它這份策略自己的數字
from pslib import data, portfolio

NEED = {1: ["診斷", "方針", "前提", "放棄"], 2: ["目標區隔", "其他三群", "對手", "定位"], 3: ["牌價", "折扣", "AI 助理", "舊客戶", "對甲的回應", "帳"], 4: ["組合", "產品線", "產能", "本季項目", "承諾", "這一季不做"], 5: ["現金", "停損", "還不知道的"]}
KEYS = {1: {"診斷": "困難 證據 另一種解釋 為什麼不選它", "方針": "方針 相反的做法"}, 2: {"目標區隔": "主攻 最在意的客戶 不是誰", "對手": "最常見的選項 甲", "定位": "一句話 獨有能力 價值 市場類別 支持 反對"},
        3: {"牌價": "計價單位 入門 標準 連鎖 為什麼", "折扣": "業務自決 主管上限 換什麼", "AI 助理": "收法", "舊客戶": "做法", "對甲的回應": "價格 理由 改做什麼"}, 4: {"產品線": "排班 出勤 徵才 AI", "產能": "用掉 留白 調人"}, 5: {"現金": "跑道 多花的現金 年底照舊 年底甲反應小 年底甲反應中 年底甲反應大 不算進來的"}}
PEOPLE = "若寧|柏彥|佩珊|家瑋|曉蓉|子晴|冠宇|宜庭|你"; TAG = rf"\[([^\[\]\s]+\.[^\[\]\s]+) ([^\[\]]+)\]"; LIST = {"入門": 890, "標準": 1490, "連鎖": 1200}
WORK = {"B1": ["RM-04"], "B2": ["RM-01", "RM-01a", "RM-01b"], "B4": ["RM-05", "RM-06"], "B5": ["RM-07"], "B6": ["RM-09"], "B7": ["RM-10", "RM-16"], "B8": ["RM-12"]}
GIVEN = {"300萬", "400萬", "600萬", "63家", "10家", "27通"}      # 題目給的，或全課都用的整數
VAGUE = r"視情況|再評估|持續觀察|滾動|適時|必要時"; LIMIT = 5200
voices = (metrics.LAB / "data/voices.md").read_text(encoding="utf-8"); said = {f"{v[0]}-{a}": t for v in re.findall(r"^## (V\d\d)(.*?)(?=^## |\Z)", voices, re.S | re.M) for a, t in re.findall(r"- (A\d)：(.+)", v[1])}


def quotes(k, err):
    for f in FILES[:5]:
        for v in re.findall(r"V\d\d-A\d", k.text[f]):
            if v not in said: err(f, f"沒有 {v} 這一段訪談")
        for q, v in re.findall(r"「([^」]+)」（(V\d\d-A\d)）", k.text[f]):
            if v in said and q.rstrip("。") not in said[v]: err(f, f"{v} 沒有說過「{q[:16]}…」")
        for name, text in re.findall(TAG, k.text[f]):
            if name.startswith("自訂."): continue
            try: v, u, _ = fact(name)
            except KeyError: err(f, f"沒有「{name}」這個數字，名稱見 facts.py names"); continue
            m = re.fullmatch(rf"([\d,.−-]+)\s*{UNIT}", text)
            if text != v if isinstance(v, str) else not m or m[2] != u or not board.near(m[1], v): err(f, f"[{name} {text}] 重算是 {show(v, u)}")
    for f in FILES[:3]:                                        # 前三份的數字要能追；條件、假設與你自己訂的價格不用
        for ln in k.text[f].splitlines():
            ln = re.sub(r"(如果|回來|假設)[^；\n]*|^- (入門|標準|連鎖|診所版|業務自決|主管上限|價格)：.*|[漲降] ?\d+%", "", re.sub(TAG, "", ln))
            for m in re.finditer(r"\d[\d,.]* ?(?:萬|%|家|筆|通)", ln):
                if m[0].replace(" ", "") not in GIVEN: err(f, f"「{m[0]}」沒有標籤，別人追不到它從哪裡來")


def check(folder):
    """回傳 (不通過的理由, 提醒)。"""
    k = Package(folder); bad, tip = [], []; err = lambda f, x: bad.append(f"{FILES[f - 1] if isinstance(f, int) else f}｜{x}")
    if miss := [f for f in FILES if not k.text[f].strip()]: return [f"{f}｜檔案不存在或是空的" for f in miss], tip
    for n, ss in NEED.items():
        for s in ss:
            if not k.rows(n, s): err(n, f"「{s}」是空的")
            for key in KEYS.get(n, {}).get(s, "").split():
                if k.rows(n, s) and not k.get(n, s, key): err(n, f"{s}：缺「{key}」")
    if bad: return bad, tip
    try: P, X, B, (tw, tk, tc), (order, extra), ways, move, cut, T, lev = k.ids("前提", "P"), k.ids("放棄", "X"), k.bets(), k.total(), k.work(), k.ways(), k.move(), k.cut(), k.stops(), k.levers()
    except ValueError as e: return [str(e)], tip
    quotes(k, err); body = {n: k.text[FILES[n - 1]] for n in range(1, 7)}; have = [i for i, _, _ in order]; bets = [b for b in B if b != "保留款"]; main = k.get(2, "目標區隔", "主攻")
    now = lambda i: extra[i][1] if i in extra else items()[i][1][1]

    # 1 前提與放棄：看得到代價，而且後面真的用到
    if len(P) < 3: err(1, f"前提只有 {len(P)} 條，至少 3 條")
    if not any(re.search(r"把握 (弱|不知道)", v) for v in P.values()): err(1, "每一條前提都很有把握。至少寫出一條弱的或不知道的")
    for i, v in P.items():
        if not re.search(r"把握 (強|中|弱|不知道)", v): err(1, f"{i} 沒寫把握（強、中、弱、不知道）")
    if len(X) < 3: err(1, f"放棄只有 {len(X)} 條，至少 3 條")
    for i, v in X.items():
        if not re.search(rf"誰失望：[^；]*({PEOPLE})", v): err(1, f"{i} 沒寫誰會失望")
        if not re.search(r"回來：[^；]*\d", v) or re.search(VAGUE, v): err(1, f"{i} 沒寫什麼情況會回來（要有數字或日期）")
        if gone := [b for b in bets if re.search(rf"(?<!\w){b}(?!\d)", v)]: err(1, f"{i} 說放棄 {gone[0]}，4-portfolio.md 卻投了它")
        if not any(re.search(rf"{i}(?!\d)", body[n]) for n in (2, 3, 4, 5)): err(1, f"{i} 只寫在第一份，後面沒有任何一份因為它而少做事")
    left = [b for b in SEG if b not in bets and not (b == "B8" and "B9" in bets) and not (b == "B9" and "B8" in bets)]
    if lost := [b for b in left if not any(re.search(rf"{b}(?!\d)", v) for v in X.values())]: err(1, f"沒有選的 {'、'.join(lost)} 不在任何一條放棄裡")

    # 2 區隔：主攻誰，錢就要在誰那裡
    if main not in data.SEGMENTS: err(2, "「主攻」要是單店、多店、連鎖、診所其中一個")
    else:
        put = {s: sum(B[b][0] for b in bets if SEG[b] == s) for s in set(SEG.values())}; top = max((s for s in put if s != "徵才"), key=put.get)
        if put.get(main, 0) <= 0 or put[top] > put[main]: err(2, f"主攻{main}，4-portfolio.md 給它 {put.get(main, 0)} 萬，最多的錢在{top}（{put[top]} 萬）")
        names = {a for a, _ in k.rows(2, "其他三群")}
        if miss := [s for s in data.SEGMENTS if s != main and s not in names]: err(2, f"其他三群：沒有交代{'、'.join(miss)}")
    for a in ("支持", "反對"):
        if not re.search(r"V\d\d-A\d", k.get(2, "定位", a)): err(2, f"定位：「{a}」要引用一段訪談")
    if m := re.search(r"第一品牌|最好用|一站式|領先|所有(店|客戶)", k.get(2, "定位", "一句話")): err(2, f"定位用了「{m[0]}」，換成任何一家公司都能說")

    # 3 定價：改了價就要有打平、生效日與舊客戶；降價的錢要回到現金
    price = {n: re.match(r"[\d,]+", v) for n, v in k.rows(3, "牌價") if n in (*LIST, "診所版")}
    if any(v is None for v in price.values()): err(3, "牌價要以數字開頭")
    elif "診所版" in price or any(int(price[n][0].replace(",", "")) != v for n, v in LIST.items() if n in price):
        if not re.search(DAY, k.get(3, "牌價", "生效日")): err(3, "牌價改了，沒有生效日")
        if "[打平." not in body[3]: err(3, "牌價改了，沒有算走掉幾成就白做（標籤 [打平.…]）")
    d = [int(m[1]) if (m := re.match(r"(\d+)%", k.get(3, "折扣", a))) else None for a in ("業務自決", "主管上限")]
    if None in d or d[0] > d[1]: err(3, "折扣：兩個百分比，業務自決不能高過主管上限")
    if re.search(r"935|最佳價", body[3]): err(3, "用了四群混在一起的 935 或「最佳價」當理由（Ch 10）")
    fee = k.get(3, "AI 助理", "收法")
    if re.match(r"加購|按量", fee) and "RM-07" not in have: err(3, "AI 要另外收費，4-portfolio.md 這一季卻沒有排 RM-07，到時候沒有用量可以算帳")
    if ("B5" in bets) != bool(re.match(r"加購|按量", fee)): err(3, f"AI 收法寫「{fee[:8]}」，組合裡{'有' if 'B5' in bets else '沒有'} B5，兩份對不起來")

    # 4 錢、人、承諾
    for b, (w, wk, c, v) in B.items():
        if b == "保留款": continue
        if b not in SEG: err(4, f"沒有 {b} 這個選項"); continue
        if abs(c - money(w, wk)) > 1: err(4, f"{b}：{w} 萬扣掉 {wk} 人週的薪水是 {money(w, wk):.0f} 萬現金，你寫 {c}")
        if not (see := re.findall(r"P\d+", v)): err(4, f"{b} 沒有寫它在賭哪一條前提")
        elif no := [p for p in see if p not in P]: err(4, f"{b} 賭的 {no[0]} 不在 1-diagnosis.md")
        low = portfolio.bets().cost_low[b]; mine = [i for i in have if i in WORK.get(b, []) or i in extra and re.search(rf"{b}(?!\d)", next(t for j, _, t in order if j == i))]
        if w < low and not re.search(r"第一段|買答案", v): err(4, f"{b} 給 {w} 萬，低於最低投入 {low}；要寫明是第一段，或是買哪個答案")
        if sum(now(i) for i in mine) > wk: err(4, f"{b} 寫 {wk} 人週，光這一季排的 {'＋'.join(mine)} 就要 {sum(now(i) for i in mine):.0f}")
        if WORK.get(b) and not mine and "下一季" not in v: err(4, f"{b} 給了錢，這一季沒有人做；不是現在做就寫「下一季」")
    if {"B8", "B9"} <= set(bets): err(4, "B8 和 B9 不能同時選")
    if "B6" in bets and "B2" not in bets: err(4, "B6 要先有 B2")
    s = [sum(v[i] for v in B.values()) for i in (0, 1, 2)]
    if (tw, tk) != (s[0], s[1]) or abs(tc - s[2]) > 1: err(4, f"合計寫 {tw} 萬、{tk} 人週、現金 {tc}，加起來是 {s[0]} 萬、{s[1]} 人週、現金 {s[2]}")
    if s[0] > BUDGET: err(4, f"組合 {s[0]} 萬，超過 {BUDGET} 萬")
    for i, n, _ in order:
        if i not in extra and n != now(i): err(4, f"{i} 的中估是 {now(i):.0f} 人週，你寫 {n:g}。要重估就用 X1 自訂一項")
        if i in extra and "假設" not in next(t for j, _, t in order if j == i): err(4, f"{i} 的人週是你估的，要寫明是假設")
        if (home := [b for b, v in WORK.items() if i in v]) and i not in CARE and not set(home) & set(bets) and not any(i in w["ids"] for w in ways.values() if w["kind"] == "交付"): err(4, f"{i} 排進這一季，{'、'.join(home)} 卻沒有選，也沒有承諾要它")
    if "RM-01b" in have and ("RM-01a" not in have or have.index("RM-01a") > have.index("RM-01b")): err(4, "RM-01b 要排在 RM-01a 後面")
    if move:
        n, day = move
        if "B9" not in bets: err(4, "徵才的人轉過來了，組合裡卻沒有 B9")
        if n > 2 or not MOVE_FROM <= day <= END or rest(day): err(4, f"徵才只有兩位工程師，最早 {MOVE_FROM} 才能換手，而且那天要上班"); move = None
        elif not re.search(r"如果|前提", k.get(4, "產能", "調人")): err(4, "調人要寫前提：冠宇還沒有被告知")
    roof = CAP + (moved(*move) if move else 0); use = sum(now(i) for i in have) + 2 * ("B9" in bets)
    for a, v in (("用掉", use), ("留白", roof - use)):
        m = re.match(r"(-?\d+(?:\.\d+)?) 人週", k.get(4, "產能", a))
        if not m or abs(float(m[1]) - v) > .06: err(4, f"產能：「{a}」重算是 {v:g} 人週（項目中估加 B9 的 2 人週；上限 {roof:g}，不是 78）")
    if use > roof: err(4, f"用掉 {use:g} 人週，上限只有 {roof:g}")
    done = simulate(have, extra, move)
    for c, q in commits().items():
        if (w := ways.get(c)) is None: err(4, f"{c} 沒有處置（{q['who']}答應的{q['what']}）"); continue
        t, paper, late = w["text"], q["form"] == "合約附約", w["day"] > q["due"]
        if not re.search(rf"；[^；]*({PEOPLE})[^；]*(說|打|談|寫|通知|回)", t): err(4, f"{c} 沒寫誰去說")
        if rest(w["day"]): err(4, f"{c} 的 {w['day']} 放假，那天沒有人上班")
        if w["way"] in ("履行", "改期") and w["kind"] != "交付": err(4, f"{c} 寫{w['way']}，就要有交付日")
        if w["way"] == "履行" and (late or set(q["need"]) - {"RM-01" if i in ("RM-01", "RM-01b") else i for i in w["ids"]}): err(4, f"{c} 不算履行：期限 {q['due']}、答應的是 {'＋'.join(q['need'])}")
        if w["way"] == "改期" and not late: err(4, f"{c} 寫改期，日期卻沒有晚於 {q['due']}")
        if paper and w["way"] == "婉拒": err(4, f"{c} 是合約附約，不能只有婉拒")
        if paper and w["way"] in ("換", "買斷") and "書面" not in t: err(4, f"{c} 是合約附約，{w['way']}要對方書面同意才成立")
        if c == "C-02" and (w["way"] == "買斷" or late) and "66,120" not in t: err(4, "C-02 沒有照約定交，要寫出減收兩個月月費 66,120 元")
        if c == "C-07" and w["kind"] == "回覆" and w["day"] > date(2027, 1, 29): err(4, "C-07 要在 2027-01-29 以前回覆投不投")
        if w["kind"] == "交付" and not w["later"]:
            p = min(.99, chance(done, w["ids"], w["day"]))
            if not w["ids"] or [i for i in w["ids"] if i not in have]: err(4, f"{c} 要交的東西沒有排進本季項目")
            elif w["sure"] is None: err(4, f"{c} 沒有寫把握")
            elif w["sure"] > p * 100 + 2.5: err(4, f"{c} 在 {w['day']} 前做完的把握，重算是 {p:.0%}，你寫 {w['sure']}%")
            elif w["sure"] < 50: err(4, f"{c} 給出去的日期只有 {w['sure']}% 把握。換日期或換範圍，現在就說")
    off = {}
    for key, v in k.rows(4, "這一季不做"):
        for i in re.findall(ID, key): off[i] = v
        if not re.search(r"X\d|下一季|徵才", v): err(4, f"這一季不做：{key[:12]} 要接到哪一條放棄（X 編號），或寫下一季")
    must = [i for i in items() if i not in ("RM-01", "RM-01a", "RM-01b") or i == "RM-01b" and "RM-01a" in have and "B2" in bets]
    if miss := [i for i in must if i not in have and i not in off]: err(4, f"{'、'.join(miss)} 沒有下落：沒排，也沒說不做")
    if both := [i for i in off if i in have]: err(4, f"{'、'.join(both)} 同時寫在本季項目與不做")
    if 0 <= roof - use < 5: tip.append(f"只留白 {roof - use:g} 人週，每項都要一倍半的時候會全部往後倒")

    # 5 現金重算；每一條前提都有停損
    get = lambda a: k.get(5, "現金", a); num = lambda a: float(m[1].replace("−", "-").replace(",", "")) if (m := re.match(r"([−-]?[\d,]+) 萬", get(a))) else None
    for t in ("公司.跑道", "公司.沒有新客破紅線"):
        if t not in get("跑道"): err(5, f"跑道要同時寫兩種算法，少了 [{t} …]")
    if num("多花的現金") != tc: err(5, f"多花的現金寫 {get('多花的現金')[:8]}，4-portfolio.md 的合計是 {tc} 萬")
    true = {c: float(cash(tc, c.removeprefix("甲"), cut)[11]) for c in CASES}; true |= {c: float(cash(tc, c, cut)[11]) for c in (LOST, SLOW)}; true["甲反應大加對策"] = float(cash(tc, "反應大", cut, lev)[11])
    for c, v in true.items():
        if c == "甲反應大加對策" and not lev or not get("年底" + c) and (c == SLOW or c == LOST and main == "連鎖"): continue
        if num("年底" + c) is None or abs(num("年底" + c) - v) > 1: err(5, f"「年底{c}」重算是 {v:.0f} 萬" + ("（含對甲降價少收的錢）" if cut else "（主攻不是連鎖，就要算新連鎖全部沒有的樣子）" if c == LOST else ""))
    for a, m in lev:
        if m < 4: err(5, f"對策：{a}最早從 2027-04 算起（M4）")
    raise_ = [t for t in T.values() if "募資" in t["act"] or "借款" in t["act"]]
    if min(true.values()) < 300 and not any(t["day"] <= date(2027, 6, 30) for t in raise_): err(5, f"最壞的情況年底剩 {min(true.values()):.0f} 萬，低於紅線，停損裡卻沒有一條在 6 月底以前啟動募資或借款")
    for i, t in T.items():
        if not date(2027, 1, 4) < t["day"] <= date(2027, 12, 31) or rest(t["day"]): err(5, f"{i} 的日期 {t['day']} 不對，或那天放假")
        if not re.search(r"\d", t["cond"]) or re.search(VAGUE, t["cond"] + t["act"]): err(5, f"{i} 到時候看不出有沒有發生")
        if no := [p for p in t["see"] if p not in P]: err(5, f"{i} 看的 {no[0]} 不在 1-diagnosis.md")
        for b in re.findall(r"(?<!\w)B\d", t["act"]):
            if b not in bets: err(5, f"{i} 要停 {b}，組合裡沒有它")
        if not re.search(PEOPLE, t["who"]): err(5, f"{i} 沒寫誰決定")
    if miss := [p for p in P if not any(p in t["see"] for t in T.values())]: err(5, f"{'、'.join(miss)} 沒有任何一條停損在看。錯了也不會有人知道")
    if not any(t["day"] <= date(2027, 3, 31) for t in T.values()): err(5, "第一次檢查晚於 3/31，第一季的錢已經花完了")
    if len({t["act"] for t in T.values()}) < 2: err(5, "每一條停損都做同一件事，等於只有一條")
    if not any("甲" in t["cond"] for t in T.values()): err(5, "沒有一條停損在看甲")
    for a, v in k.rows(5, "還不知道的"):
        if not re.search(rf"({PEOPLE}).*{DAY}", v): err(5, f"還不知道的：「{a[:12]}」要寫誰、哪天會知道")

    # 6 董事會的一頁：借 Ch 38 的檢查，加上這份策略自己的數字
    mine = {"額度": BUDGET, "投入合計": tw, "薪水": tw - tc, "多花的現金": tc, "保留款": B.get("保留款", (0,))[0], "保留款上限": 30, **{f"組合{b}": B[b][0] for b in bets}, **{"年底" + c: v for c, v in true.items()}}
    old = {"年底現金", "破紅線機會", "歸零機會低", "歸零機會高", "投資全花的年底現金", "投入額度", "額外現金", "分段現金", "第一段", "第一段現金"}      # 照 600 萬的示範算的，這裡不能用
    def lookup(tag):
        if tag in mine: return "萬", float(mine[tag]), "這份策略", False
        if tag in old: raise KeyError(tag)
        if "." in tag: v, u, how = fact(tag); return u, v, how, False
        return metrics.lookup(tag)
    board.lookup = lookup
    try: bad += [f"{FILES[5]}｜{x}" for x in board.check(body[6])]
    finally: board.lookup = metrics.lookup
    used = set(re.findall(r"<!--(.+?)-->", body[6])); xs = set(re.findall(r"X\d+", " ".join(u for u in used if u[0] == "X")))
    if len(xs & set(X)) < min(3, len(X)): err(6, f"只看得到 {len(xs & set(X))} 條放棄（在那一行後面加 <!--X1-->）。陳董想先看你們不做什麼")
    if xs - set(X): err(6, f"{'、'.join(sorted(xs - set(X)))} 不在 1-diagnosis.md")
    if not {"額度", "多花的現金"} <= used: err(6, "額度和多花的現金要分開寫（標籤：額度、多花的現金）")
    worst = min(("年底" + c for c in CASES), key=lambda c: true[c[2:]])
    if worst not in used: err(6, f"沒有告訴董事會最壞的情況：{worst} {true[worst[2:]]:.0f} 萬")
    for w, n in (("甲", "甲的免費公告"), ("標單", "那張標單怎麼處理")):
        if w not in body[6]: err(6, f"沒有寫{n}")
    if re.search(r"徵才[^。\n]*(下架|關閉|收掉)", body[6]): err(6, "把徵才下架寫進董事會資料。冠宇 2/12 以前還沒被告知，寫「去留 → 日期」")
    ask = k.sec[FILES[5]].get("請董事會決定", "")
    for t in set(re.findall(DAY, ask)):
        if t not in body[4] + body[5]: err(6, f"請董事會決定的 {t}，在組合與停損裡都找不到")
    if (n := sum(len(re.sub(r"\s", "", body[i])) for i in range(1, 6))) > LIMIT: err(1, f"前五份合計 {n:,} 字，超過 {LIMIT:,}")
    return bad, tip


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    fail = 0
    for a in sys.argv[1:]:
        bad, tip = check(Path(a)); fail += bool(bad); k = Package(a)
        print(f"{Path(a).name}：" + (f"FAIL，{len(bad)} 個問題" if bad else f"PASS（主攻{k.get(2, '目標區隔', '主攻')}、{k.total()[0]} 萬、放棄 {len(k.ids('放棄', 'X'))} 條、停損 {len(k.stops())} 條）")); [print(f"  ✗ {b}") for b in bad]; [print(f"  · {t}") for t in tip]
    sys.exit(1 if fail else 0)
