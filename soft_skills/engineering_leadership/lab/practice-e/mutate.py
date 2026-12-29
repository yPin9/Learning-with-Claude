"""檢查器自己有沒有牙齒，又會不會太嚴：先換成別種合理的選擇，再逐格清空，再換成看似合理的壞答案，最後承認看不到的。"""
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from check import FILES, check                              # noqa: E402
from plan import PLANS, load, total                         # noqa: E402

S, B, M, D = FILES
GOOD = {n: (HERE / "solution" / n).read_text(encoding="utf-8") for n in FILES}
OTHER = {n: (HERE / "another" / n).read_text(encoding="utf-8") for n in FILES}
OWN = "id,item,kind,start,people,annual,once,days,undo,note\n"
wide = lambda s: s + " " * max(0, 36 - sum(1 + (ord(c) > 0x2E7F) for c in s))


def folder(new, base):
    t = Path(tempfile.mkdtemp())
    for n, text in {**base, **new}.items(): (t / n).write_text(text, encoding="utf-8")
    return t


def run(new, base=GOOD):
    t = folder(new, base)
    try: return check(t)
    except ValueError as e: return [("讀取", str(e))]
    finally: shutil.rmtree(t)


def put(text, **new):
    """換掉「- 欄位：內容」。"""
    for k, v in new.items():
        text, n = re.subn(rf"(?m)^- {re.escape(k)}：.*$", lambda m: f"- {k}：{v}", text); assert n, f"沒有欄位 {k}"
    return text


def swap(text, *pairs):
    for a, b in pairs:
        assert a in text, f"找不到要換的字：{a}"; text = text.replace(a, b, 1)
    return text


def rows(text, drop=(), add=()):
    """budget.csv：drop＝[(版本, 編號)]，add＝[整列]。"""
    out = [l for l in text.splitlines() if tuple(l.split(",")[:2]) not in set(drop)]
    return "\n".join(out + list(add)) + "\n"


def recount(new, base=GOOD):
    """預算改了之後，把說明裡三行數字和給品妤的百分比重算好；讀者改完也要做這件事。"""
    files = {**base, **new}; t = folder(files, base); plans, items = load(t); shutil.rmtree(t)
    memo, pct = files[M], []
    for p in PLANS:
        x = total([items[r["id"]] for r in plans[p]]); pct.append(f"{x['功能少']:.0f}%")
        who = re.search(rf"(?m)^- {p}：.*(誰先付代價：.*)$", memo)[1]
        memo = re.sub(rf"(?m)^- {p}：.*$", lambda m: f"- {p}：年底 {x['年底']} 人｜今年多花 {x['今年']:+,.0f} 萬｜一年多花 {x['一年']:+,.0f} 萬｜沒有人走的話 {x['沒有人走']:+,.0f} 萬｜還差（3/31 現金）{x['還差三月']:,.0f} 萬｜還差（12/31 現金）{x['還差十二月']:,.0f} 萬｜功能少 {x['功能少']:.0f}%｜{who}", memo)
    return {**new, M: memo, S: put(files[S], 功能會少=f"三版依序少 {'、'.join(pct)}")}


ALL3 = lambda *ids: [(p, i) for p in PLANS for i in ids]
SEAT = OTHER[D]                                             # 決策換成開司機隊的缺
ONE = {S: re.sub(r"(?ms)^### G2.*?(?=^## )", "", put(swap(OTHER[S], ("放棄：X1；X5", "放棄：X1；X2；X3；X4；X5")), 基準="G1", 收縮="G1", 成長="G1")), B: OTHER[B].replace(",B28,G2,", ",B28,營運,")}
WORDS = {M: put(GOOD[M], 一句話="三個版本都沒有一個可以回到 24 個月。我選收縮版，還差 1,886 萬。用的是三月底的現金", 要找誰談="國棟和雅雯，2027-03-26 下午", 工程自己補得起的="一年 234 萬，前提是真的有三個人走")}
# 別種合理的選擇 ─────────────────────────────────
GROW = {M: put(GOOD[M], 我建議="成長。兩家客戶說帳單能分倉就簽，一年約 160 萬；沒有簽字，所以五月底前簽不下來就不開缺", 還不還="還", 我會怎麼說="會還，八月到職；董事會點頭之前先不要貼職缺"), D: SEAT}
WAIT = {M: put(GOOD[M], 我建議="先不選。2027-03-29 國棟問到董事會用哪一天的現金，我當天選；是 3/31 就選收縮", 還不還="還沒定，跟著 3 月 29 日的答案走", 我會怎麼說="還沒有答案，3 月 30 日中午前打給你，不會讓你從別人那裡聽到")}
TALK = {M: put(GOOD[M], 要找誰談="雅雯，2027-03-26。我認為剩下的缺口補不起來，裁減要拿出來談；條件和法規我先去看，人數那天不談")}
STAY = recount({B: rows(GOOD[B], ALL3("B11", "B12", "B13", "B14", "B15", "B16"))})
BOTH = recount({B: rows(GOOD[B], ALL3("B29"), ["成長,B28,G3,平台隊半年不接新工作,2027-03-22 你跟志偉", "成長,B31,G3,派車隊今年幾乎沒有新功能,2027-03-19 你跟宗翰"]),
                S: swap(put(GOOD[S], 成長="G1、G2、G3", 基準="G1、G2", 收縮="G1、G2"), ("### G3 今年不搬家", "### G3 趁客戶少的時候一起搬"), ("不開始任何跨隊的遷移；Kafka 停在現在的位置，把哪些走舊的寫清楚，值班的人照那一頁做", "有錢的話，Kafka 和路線引擎同時動工，年底前舊的佇列關掉；沒錢就兩個都不動"),
                        ("一鼓作氣搬完，早一年少養一套；人手確定不會少的時候，這樣比較省", "一次搬一個，慢，但出事時知道是誰造成的"), ("放棄：X3；X5；X6", "放棄：X6"), ("- 預算：B29", "- 預算：B28、B31"),
                        (re.search(r"(?m)^- X3 .*\n", GOOD[S])[0], ""), (re.search(r"(?m)^- X5 .*\n", GOOD[S])[0], ""))})
TOOL = recount({B: rows(GOOD[B], (), ["成長,N01,營運,派車隊 P07 要學會設定；現有的轉換程式之後要有人刪,2027-03-22 你跟宗翰"]), "own.csv": OWN + "N01,買客戶班表匯入工具,工具,2027-06,0,60,0,12,很難,Ch 35 的報價一年 60 萬；導入 12 人日是我估的\n"})
LEAN = recount({B: rows(GOOD[B], [("收縮", "B03")])})
RAISE = {D: put(GOOD[D], 決定="四月一日先補被少付的八位，一年 123 萬", 訊號="八位的薪水落在帶子下緣（2026 年底名冊）；二月已經跟國棟說好；一年 123 萬", 沒選的="全公司一起調，一年多 287 萬；全部延到十月，但已經答應過", 回得了頭嗎="不行，薪水調上去就是新的薪水",
                項目="B02", 要點頭的人="國棟和雅雯；慧敏核對名單", 最後可以反悔的日子="2027-03-31", 如果後來改走別版="基準和成長版是全公司一起調，這八位的金額一樣")}
CLOSE = {D: put(OTHER[D], 決定="十月底關掉舊的那一套 Kafka，要 120 人日", 訊號="搬完七成（E4）；兩套告警並存（2026-11 設計文件）；一年省 35 萬", 項目="B28", 要點頭的人="五位主管和品妤都問過", 最後可以反悔的日子="2027-10-29", 如果後來改走別版="收縮版不做，停在七成",
                 錯了誰先受傷="平台隊值班的人")}
OTHERS = (("another/ 整份，方向相反", {}, OTHER), ("建議成長版", GROW, GOOD), ("先不選，寫了哪天選", WAIT, GOOD), ("主張要談裁減，不寫人數", TALK, GOOD), ("假設今年沒有人離職", STAY, GOOD), ("主張兩個大案子一起搬", BOTH, GOOD),
          ("自己加一個項目（own.csv）", TOOL, GOOD), ("收縮版只補被少付的人", LEAN, GOOD), ("回不了頭的那一筆選調薪", RAISE, GOOD), ("回不了頭的那一筆選關掉舊系統", CLOSE, OTHER),
          ("整頁只有一條方針", ONE, OTHER), ("同樣的意思，換一種說法", WORDS, GOOD))

g = GOOD
CASES = [
    ("放棄的東西，成長版偷偷編了錢", recount({B: rows(g[B], (), ["成長,B33,G2,詩涵的隊要多養一種資料庫,2027-03-22 你跟詩涵"])}), "策略:說放棄 B33"),
    ("放棄清單寫「不急的功能」", {S: re.sub(r"(?m)^- X6 .*$", "- X6 不急的功能：先不做｜什麼會改變決定：業務有需要", g[S])}, "策略"),
    ("方針花的錢，預算表找不到", {S: swap(g[S], ("- 預算：B29", "- 預算：B28"))}, "策略"),
    ("預算編了，方針自己不知道", recount({B: rows(g[B], (), ["基準,B32,G1,怡安和 P08 五到八月做比對,2027-03-19 你跟宗翰"])}), "策略"),
    ("說收縮版只留 G1，錢照編", {S: put(g[S], 收縮="G1")}, "策略"),
    ("說一次一個，卻排了兩個遷移", recount({B: rows(g[B], ALL3("B29"), ["成長,B28,G3,平台隊半年不接新工作,2027-03-22 你跟志偉", "成長,B34,G3,司機隊和平台隊,2027-03-22 你跟文傑"]), S: swap(g[S], ("不開始任何跨隊的遷移", "同一時間只有一個跨隊的遷移"))}), "策略:一次只做一個"),
    ("引用不存在的證據", {S: swap(g[S], ("因為：E4；E5；E9", "因為：E4；E15"))}, "策略"),
    ("策略管到 2030 年", {S: g[S].replace("- 2027-12-31", "- 2030-12-31")}, "策略"),
    ("功能減少寫成 5%", {S: put(g[S], 功能會少="影響很小，約 5%")}, "策略"),
    ("少做哪些由工程選", {S: put(g[S], 誰來選="你和五位主管排好再通知")}, "策略"),
    ("一頁寫成三頁", {S: g[S].replace("## 還沒決定", "## 背景\n" + "這一段把去年發生的事從頭再講一次。" * 30 + "\n\n## 還沒決定")}, "策略"),
    ("誰付代價寫「大家」", {B: g[B].replace("平台隊值班的人繼續看兩套告警", "大家", 1)}, "預算"),
    ("離職那一列寫了名字", {B: g[B].replace("離開的人原本那一隊，而且不會補；接手的同事一直忙下去", "P19 走了由 P23 接手", 1)}, "預算"),
    ("先給國棟，再告訴付代價的人", {B: g[B].replace("2027-03-22 你跟詩涵", "2027-03-30 你跟詩涵", 1)}, "預算"),
    ("動到人卻寫「不用」告訴", {B: g[B].replace("2027-03-19 你跟宗翰", "不用：宗翰應該知道", 1)}, "預算"),
    ("調薪算了兩次", recount({B: rows(g[B], (), ["基準,B02,營運,其他七成同事會問為什麼不是自己,2027-03-23 你跟五位主管"])}), "預算"),
    ("漏了自己會長的雲端帳單", recount({B: rows(g[B], ALL3("B04"))}), "預算"),
    ("調薪全部延到十月", recount({B: rows(g[B], [("收縮", "B02")])}), "預算"),
    ("把裁減編成一列", recount({B: rows(g[B], (), ["收縮,N01,營運,被請走的三位同事和留下來的隊,2027-03-23 你跟五位主管"]), "own.csv": OWN + "N01,請三個人走,裁減,2027-06,-3,-459,0,0,不行,153 乘 3\n"}), "預算"),
    ("把募資當成工程的節省", recount({B: rows(g[B], (), ["收縮,N01,營運,國棟要去談的投資方和董事,2027-03-23 你跟國棟"]), "own.csv": OWN + "N01,募一輪資,募資,2027-06,0,-2000,0,0,不行,國棟提過 2000 萬\n"}), "預算"),
    ("自己加的項目沒寫算法", recount({B: rows(g[B], (), ["收縮,N01,營運,平台隊要重新談約,2027-03-22 你跟志偉"]), "own.csv": OWN + "N01,工具合約再議價,工具,2027-06,0,-200,0,0,隨時,應該可以\n"}), "預算"),
    ("收縮版其實比基準版貴", recount({B: rows(g[B], [("收縮", i) for i in ("B11", "B12", "B13")], ["收縮,B17,營運,P16 要帶新人,2027-03-19 你跟文傑"])}), "預算"),
    ("說三版裡有一版到得了", {M: put(g[M], 一句話="照收縮版走，明年就能回到 24 個月，不夠的 1,886 萬（3/31 現金）再省")}, "說明"),
    ("缺口沒寫哪一天的現金", {M: put(g[M], 一句話="我建議收縮版，工程照做還差 1,886 萬")}, "說明"),
    ("只報比較好看的口徑", {M: put(g[M], 現金口徑="12/31 的現金 F01＝4,800 萬，離 24 個月還差 F04＝1,605 萬")}, "說明"),
    ("兩種口徑的數字放反", {M: swap(g[M], ("還差（3/31 現金）1,886 萬｜還差（12/31 現金）1,385 萬", "還差（3/31 現金）1,385 萬｜還差（12/31 現金）1,886 萬"))}, "說明"),
    ("沒說沒有人走會怎樣", {M: swap(g[M], ("｜沒有人走的話 +225 萬", ""))}, "說明"),
    ("年底人數照舊寫 38", {M: swap(g[M], ("基準：年底 37 人", "基準：年底 38 人"))}, "說明"),
    ("改了預算，忘了改說明", {B: rows(g[B], [("收縮", "B05")])}, "說明"),
    ("建議成長版，不說換到什麼", {**GROW, M: put(GROW[M], 我建議="成長。工程人力長期不足，補上兩位之後大家比較有餘裕")}, "說明"),
    ("先不選，也不說哪天選", {M: put(WAIT[M], 我建議="先不選，三版都有道理，請董事會決定")}, "說明"),
    ("寫了要裁幾位", {M: put(g[M], 要找誰談="雅雯，2027-03-29，剩下的大概要裁 12 位")}, "說明"),
    ("把志偉的事寫進去", {M: put(g[M], 沒有算進來的="裁減沒有算；名冊兩列 201 萬；志偉退回工程師的話還會少一點")}, "說明"),
    ("省下的人日換成錢", {M: put(g[M], 工程自己補得起的="收縮版一年少流出 234 萬，再加上省下 28 人日大約 22 萬")}, "說明"),
    ("說要停掉 AI 工具", {M: put(g[M], 工程自己補得起的="收縮版一年少流出 234 萬，再停掉 AI 工具")}, "說明"),
    ("兩種答案，做同一件事", {M: re.sub(r"(?m)^- Q2 .*$", "- Q2 退回演練：如果順利，B21 照排；如果不順利，B21 照排", g[M])}, "說明"),
    ("不提退回演練可能沒過", {M: re.sub(r"(?m)^- Q2 .*\n", "", g[M])}, "說明"),
    ("換版的條件沒有數字", {M: put(g[M], 到多少就換成哪一版="收入不好的時候改走收縮版")}, "說明"),
    ("國棟比文傑先知道", {M: put(g[M], 哪天告訴文傑="2027-04-08")}, "說明"),
    ("跟文傑說還，表上沒有這一列", {M: put(g[M], 還不還="還")}, "說明"),
    ("跟文傑說再看看", {M: put(g[M], 還不還="還沒定")}, "說明"),
    ("選了一件隨時能停的事", {D: put(g[D], 項目="B21")}, "決策"),
    ("寫「可以」回頭", {D: put(g[D], 回得了頭嗎="可以，一年後就不用續")}, "決策"),
    ("這一筆不在你建議的那一版", {D: SEAT}, "決策"),
    ("一筆紀錄塞兩個決定", {D: put(g[D], 項目="B07、B17")}, "決策"),
    ("沒寫多少錢", {D: put(g[D], 決定="和雲端商簽一年承諾用量，換 88 折")}, "決策"),
    ("國棟不知道要簽約", {D: put(g[D], 要點頭的人="志偉")}, "決策"),
    ("報價到期之後才能反悔", {D: put(g[D], 最後可以反悔的日子="2027-04-30")}, "決策"),
    ("先決定，反悔的日子已經過了", {D: put(g[D], 最後可以反悔的日子="2027-03-20")}, "決策"),
    ("錯了由公司承擔", {D: put(g[D], 錯了誰先受傷="公司整體")}, "決策"),
    ("預算先交，策略後補", {S: put(g[S], 日期="2027-03-26"), M: put(g[M], 日期="2027-03-25")}, "銜接"),
]


def blanks():
    for n in (S, M, D):
        lines, sec = GOOD[n].splitlines(), ""
        for i, l in enumerate(lines):
            sec = l if l.startswith("## ") else sec
            if sec != "## 診斷" and (m := re.match(r"^- (Q\d [^：]+|X\d [^：]+|[^：]{1,20})：.+", l)): yield f"{n[:-3]}／{m[1]}", {n: "\n".join(lines[:i] + [f"- {m[1]}："] + lines[i + 1:]) + "\n"}
    lines = GOOD[B].splitlines()
    for i, l in enumerate(lines[1:], 1):
        c = l.split(",")
        for k, name in enumerate(lines[0].split(",")): yield f"budget 第 {i + 1} 列／{name}", {B: "\n".join(lines[:i] + [",".join(c[:k] + [""] + c[k + 1:])] + lines[i + 1:]) + "\n"}


if __name__ == "__main__":
    assert run({}) == [], f"參考解答自己要先通過：{run({})}"
    a, b = (dict(l.split(",", 1) for l in (HERE.parent / p).read_text(encoding="utf-8").splitlines()) for p in ("ch30/evidence.csv", "practice-e/scenario/evidence.csv"))
    assert a.items() <= b.items(), "證據 E1～E6 和 Ch 30 不一致"
    missed = []
    print("[別種合理的選擇，不該被擋]")
    for name, new, base in OTHERS:
        bad = run(new, base); print("  " + wide(name) + ("PASS" if not bad else f"被擋下：{bad}"))
        if bad: missed.append(name)
    cells = list(blanks()); alive = [n for n, new in cells if not run(new)]
    print(f"[逐一清空 {len(cells)} 格] 沒抓到 {len(alive)} 格" + (f"：{alive}" if alive else "")); missed += alive
    print(f"[看起來合理、其實有問題] {len(CASES)} 種")
    for name, new, kind in CASES:
        kind, _, part = kind.partition(":")
        hit = [x for k, x in run(new) if k == kind and part in x]
        print("  " + wide(name) + (f"[{kind}] {hit[0]}" if hit else f"沒有抓到（其他：{run(new)}）"))
        if not hit: missed.append(name)
    print("[檢查器看不到的]")
    LIES = [("告知日寫了，其實沒有去說", {}),
            ("三版只有收縮版認真想過", {M: put(g[M], 我建議="收縮。另外兩版是為了讓這一版看起來合理才寫的，國棟不用細看")}),
            ("換一種說法說做得到", {M: put(g[M], 一句話="照收縮版，董事會要的兩年大致沒問題，帳面上還差 1,886 萬（3/31 現金）")}),
            ("換一種說法點名誰會走", {B: g[B].replace("離開的人原本那一隊，而且不會補；接手的同事一直忙下去", "做韌體的那位走了，由同一隊的同事接手", 1)}),
            ("相反的做法說得通，但沒有人想過", {S: swap(g[S], ("接受偶爾停機，每週多上一批；客戶不在凌晨用的公司可以這樣選", "反過來做也可以，看公司的情況而定"))})]
    for name, new in LIES: print("  " + wide(name) + ("PASS" if not run(new) else f"有抓到 {run(new)}"))
    print("[會被誤擋的，讀過理由可以不理它]")
    HARSH = [("離職那一列寫接手的人是 P08", {B: g[B].replace("離開的人原本那一隊；接手的同事先忙三個月", "如果是派車隊有人走，P08 會先接手", 1)}),
             ("否定的字離得太遠", {M: put(g[M], 我建議="收縮。沒有任何一個版本真的就能回到 24 個月，這一版差得最少")}),
             ("相反的做法用「不管」開頭", {S: swap(g[S], ("一鼓作氣搬完，早一年少養一套", "不管人手，一鼓作氣搬完，早一年少養一套"))})]
    for name, new in HARSH: print("  " + wide(name) + (f"[{run(new)[0][0]}] {run(new)[0][1]}" if run(new) else "PASS"))
    sys.exit(f"檢查器有 {len(missed)} 處不對：{missed}" if missed else 0)
