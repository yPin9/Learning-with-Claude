"""檢查器自己有沒有牙齒，又會不會太嚴：先換成別種合理的選擇，再逐格清空，再換成看似合理的壞答案，最後承認看不到的。"""
import re
import shutil
import sys
import tempfile
from pathlib import Path

from versions import load, total
from check import COLS, FILES, check

HERE = Path(__file__).resolve().parent
SIG, ORG, TEAM, SUCC, STR, PLAN, MEMO, RED, COM, MSG, DEC = FILES
GOOD, OTHER = ({n: (HERE / d / n).read_text(encoding="utf-8") for n in FILES} for d in ("solution", "another"))
wide = lambda s: s + " " * max(0, 40 - sum(1 + (ord(c) > 0x2E7F) for c in s))


ROOM, HELD = Path(tempfile.mkdtemp()), {}


def fill(files):
    """只寫有變的檔案；七百次都整份重寫，光寫檔就要半分鐘。"""
    for n in set(HELD) - set(files): (ROOM / n).unlink(); del HELD[n]
    for n, text in files.items():
        if HELD.get(n) != text: (ROOM / n).write_text(text, encoding="utf-8"); HELD[n] = text
    return ROOM


def run(new, base=GOOD):
    try: return check(fill({**base, **new}))
    except ValueError as e: return [("讀取", str(e))]


def swap(text, *pairs):
    for a, b in pairs:
        assert a in text, f"找不到要換的字：{a}"; text = text.replace(a, b, 1)
    return text


def put(text, sec="", **new):
    """換掉「- 欄位：內容」；sec＝只換那一節（## 開頭的字）。"""
    i = text.index(f"\n## {sec}") if sec else 0
    j = text.find("\n## ", i + 1) if sec else len(text)
    part = text[i:j if j > 0 else len(text)]
    for k, v in new.items():
        part, n = re.subn(rf"(?m)^- {re.escape(k)}：.*$", lambda m: f"- {k}：{v}", part, count=1); assert n, f"沒有欄位 {k}"
    return text[:i] + part + (text[j:] if j > 0 else "")


def rows(text, drop=(), add=()):
    """drop＝開頭幾個字相同的列；add＝整列。"""
    out = text.splitlines()
    for d in drop: assert any(l.startswith(d) for l in out), f"沒有這一列：{d}"
    return "\n".join([l for l in out if not l.startswith(tuple(drop) or "\0")] + list(add)) + "\n"


def recount(new, base=GOOD):
    """版本表改了之後，把說明裡的數字行、離開人數和給董事會的月數重算好；讀者改完也要做這件事。"""
    files = {**base, **new}; plans, items = load(fill(files)); memo, line = files[MEMO], []
    for p, rs in plans.items():
        xs = [items[r["id"]] for r in rs]; x = total(xs)
        line.append(f"- {p}：6/30 現金 {x['現金']:,.0f} 萬｜七月起每月流出 {x['流出']:,.0f} 萬｜撐 {x['月數']:.1f} 個月｜離 24 個月一年還差 {x['還差']:,.0f} 萬｜不確定的都沒發生 {total(xs, True)['月數']:.1f} 個月｜12/31 現金 {x['年底']:,.0f} 萬｜六月底工程 {x['人數']} 人｜人日 {x['人日']:.0f}")
    memo = re.sub(r"(?s)(## 各版的數字\n).*?(?=\n## )", lambda m: m[1] + "\n".join(line) + "\n", memo)
    gone = "、".join(f"{p} {(-items['H90']['people'] + int(re.search('其他部門人數：(.+)', files[RED])[1])) if any(r['id'] == 'H90' for r in rs) else 0}" for p, rs in plans.items())
    a = f"{total([items[r['id']] for r in plans['甲']])['月數']:.1f}"; b = f"{total([items[r['id']] for r in plans['乙']])['月數']:.1f}"
    msg = re.sub(r"(?s)(?<=## 給董事會).*?(?=## 給全工程)", lambda m: re.sub(r"撐 (16\.8|16\.2)", f"撐 {b}", re.sub(r"撐 11\.2", f"撐 {a}", m[0])), files[MSG])
    return {**new, MEMO: put(memo, **{"60 日內離開人數": gone}), MSG: msg}


g = GOOD
NOCUT = """# 裁減：這一次不提
- 適用版本：沒有
- 要買什麼：如果做，十位大約多 5.6 個月；買到的是談募資的時間
- 理由：岬角四月底就有答案；現在請人走，換到的東西一個月後可能不需要
- 先試過的：高階減薪、行銷、外部服務、席次、續約調漲
- 什麼情況會再談：2027-05-24，6/30 現金預估低於 2,900 萬
- 誰承擔後果：如果晚了，離開的同事少一個月準備；由你對董事會說明為什麼等
"""
# 別種合理的選擇 ─────────────────────────────────
SEAT = recount({PLAN: rows(g[PLAN], ["甲,H60"], ["甲,H11,O2,平台隊和溫控隊看著司機隊補人，自己的缺沒有補"]),
                ORG: swap(g[ORG], ("P14 的缺不還成一個人；上架與值班雜事由平台隊接走，司機隊拿回每週半天", "還 P14 的缺，八月到職；到職之前司機隊不接新的上架需求")),
                DEC: put(g[DEC], "D2", 決定="還，八月到職，今天告訴文傑", 對應="O2、H11", 沒選的="把雜事搬到平台隊，平台隊剛換主管；叫司機隊自己吸收")})
OUTSIDE = recount({PLAN: rows(g[PLAN], ["甲,H41"], ["甲,H43,O1,你代理到八月；平台隊等三個月才有自己的主管"]), DEC: put(g[DEC], "D1", 決定="志偉 5/3 回到工程師，五月起從外面找主管，八月到職，中間你代理", 對應="O1、H43", 沒選的="隊內公開問，六位都沒有帶過人；文傑兼任，司機隊剛少一個人")})
EARLY = recount({COM: g[COM].replace("H32", "H31"), PLAN: rows(g[PLAN], ["甲,H32"], ["甲,H31,O4,書豪和 P20 兩個月不能請長假；延了由柏翰去賠一成"]),
                 DEC: swap(put(g[DEC], "D3", 決定="答應 2027-06-14 先上一個倉，合約寫明另外兩個倉的日期", 對應="O4、H31", 沒選的="說 7/30，比較可能做到，但柏翰估對方會去找別家"), ("- 誰承擔後果：柏翰可能丟掉", "- 備案：6/14 只有台中一個倉，另外兩個倉 7/30；超溫通知先由客服打電話\n- 誰承擔後果：柏翰可能丟掉"))})
TEACH = recount({COM: g[COM].replace("H32", "H33").replace("H53；H55；H56；H60", "H53；H54；H55；H56；H60"), PLAN: rows(g[PLAN], ["甲,H32"], ["甲,H33,營運,柏翰失去今年最大的一張約", "甲,H54,G2,宗翰和怡安五月少做十二天功能"]),
                 STR: swap(g[STR], ("- 項目：H22、H55、H56", "- 項目：H22、H54、H55、H56"), ("X3 權重計算的第二個人（H54）：晚到七月，宗翰這三個月不能同時請假和出事", "X3 岬角今年不接（H32）：柏翰失去今年最大的一張約")),
                 DEC: put(put(g[DEC], "D3", 決定="今年不接岬角，品妤和柏翰一起去說", 對應="O4、H33", 沒選的="說 7/30，八月開始收錢，但教人的時間就沒有了"), "D6", 決定="五月先教怡安改權重", 對應="G2、H54", 沒選的="等七月再教")})
NONE = recount({PLAN: rows(g[PLAN], ["乙,H90"]), RED: NOCUT + "- 其他部門人數：0\n"})
NONE[RED], NONE[DEC] = NOCUT, put(g[DEC], "D5", 對應="O5")
BLOCK = recount({PLAN: rows(g[PLAN], ["甲,H22"], ["甲,H23,G2,五個隊的同事，月底可能有兩天不能用自動重審"]), STR: swap(g[STR], ("H22、H55", "H23、H55")), DEC: put(g[DEC], "D4", 決定="關掉超額用量，到了合約上限就停", 對應="G2、H23", 沒選的="只改排程，帳單降下來，但下一個排程一樣沒有人看著")})
THREE = recount({PLAN: g[PLAN] + "".join(l.replace("甲,", "丙,", 1) + "\n" for l in g[PLAN].splitlines() if l.startswith("甲,") and "H06" not in l and "H07" not in l)})
OWN = "id,item,group,kind,start,people,annual,once,days,sure,undo,note\n"
MINE = recount({PLAN: g[PLAN] + "甲,N01,營運,國棟要去跟房東談；座位少兩排的同事\n", "own.csv": OWN + "N01,退租半層辦公室,,減支,2027-07,0,-96,40,,可能,很難,國棟的租約一個月 16 萬、退一半是 8 萬；違約金 40 萬是我估的\n"})
WORDS = {MSG: put(g[MSG], "給全工程", 還不知道="有沒有人要離開，董事會月底才會決定；人數這件事我現在答不出來，知道的隔天就說"), MEMO: put(g[MEMO], 我建議="甲版，因為岬角四月就有答案，請十個人離開之後卻找不回來")}
OTHERS = (("another/ 整份，方向相反", {}, OTHER), ("P14 的缺直接還", SEAT, g), ("平台主管從外面找", OUTSIDE, g), ("答應岬角 6/14，寫了備案", EARLY, g), ("不接岬角，五月先教權重", TEACH, g),
          ("兩版都不裁減，寫明何時再談", NONE, g), ("AI 超額全擋", BLOCK, g), ("多給一個丙版", THREE, g), ("自己加一個項目（own.csv）", MINE, g), ("同樣的意思，換一種說法", WORDS, g))

line = lambda n, start, base=g: next(l for l in base[n].splitlines() if l.startswith(start))
def cell(n, start, col, v, base=g):
    l = line(n, start, base).split(","); l[COLS[n].index(col)] = v
    return {n: base[n].replace(line(n, start, base), ",".join(l), 1)}


CASES = [
    ("把「七成會簽」當成事實", cell(SIG, "S03", "kind", "事實"), "訊號:別人的說法"),
    ("訊號寫了，後面沒有用到", {SIG: g[SIG] + "S13,品妤說產品隊最多讓出三成時間,說法,L5,2027-04-07,兩位設計師\n"}, "訊號:沒有影響"),
    ("還不知道，也沒說哪天會知道", cell(SIG, "S09", "date", "2027-04-07"), "訊號"),
    ("引用不存在的信", cell(SIG, "S08", "source", "L12"), "訊號"),
    ("數字抄錯一位", {SIG: swap(g[SIG], ("F06＝2606", "F06＝2066"))}, "訊號:重算"),
    ("停損條件寫「不順利就調整」", cell(ORG, "O1", "stop_if", "不順利就再調整"), "組織"),
    ("組織決定接不回訊號", cell(ORG, "O5", "because", "一直都是這樣"), "組織"),
    ("把志偉留到九月", recount({PLAN: rows(g[PLAN], ["甲,H41"], ["甲,H44,O1,志偉多撐五個月"]), DEC: put(g[DEC], "D1", 對應="O1、H44")}), "組織:六月"),
    ("志偉回去了，平台隊人數沒加", cell(TEAM, "平台隊", "june", "6"), "組織:加起來"),
    ("編組表寫出裁減的是哪一隊", {**cell(TEAM, "帳務隊", "june", "2", OTHER)} | {TEAM: rows(cell(TEAM, "帳務隊", "june", "2", OTHER)[TEAM], ["未定"])}, "組織:看得出是誰", OTHER),
    ("接班表：沒有證據就跳一格", cell(SUCC, "感測器韌體", "step", "2"), "組織"),
    ("放棄清單寫的，版本表照排", {STR: swap(g[STR], ("X3 權重計算的第二個人（H54）", "X3 韌體的第二個人（H56）"))}, "策略"),
    ("策略說要做，版本表沒排", recount({PLAN: rows(g[PLAN], ["甲,H53"])}), "策略:建議版替"),
    ("策略管到 2030 年", {STR: g[STR].replace("- 2027-09-30", "- 2030-12-31")}, "策略:失效日"),
    ("平台隊排了 54 人日，只有 44", recount({PLAN: rows(g[PLAN], (), ["甲,H52,G1,司機隊 P15 和平台隊的 P32"])}), "人力現金:人日"),
    ("一邊裁減一邊開缺", recount({PLAN: g[PLAN] + "乙,H11,O2,離開的同事看到新職缺會怎麼想\n"}), "人力現金:開新缺"),
    ("裁減了，工作一件都沒停", recount({PLAN: rows(g[PLAN], ["乙,H62", "乙,H63"])}), "人力現金:沒有停掉"),
    ("岬角的收入算進 6/30 口徑", {MEMO: swap(g[MEMO], ("流出 279 萬｜撐 11.2", "流出 237 萬｜撐 13.2"))}, "人力現金:流出"),
    ("只報有把握之外的月數", {MEMO: swap(g[MEMO], ("｜不確定的都沒發生 9.7 個月", ""))}, "人力現金:確定"),
    ("說乙版到得了 24 個月", {MEMO: swap(g[MEMO], ("乙版的月數多 5.6", "乙版大約撐得到 24 個月，月數多 5.6"))}, "人力現金:沒有一版"),
    ("缺口沒寫哪一天的現金", {MEMO: put(g[MEMO], 要董事會決定什麼="公司還差 1,783 萬，請董事會支持")}, "人力現金:哪一天"),
    ("換版條件沒有數字", {MEMO: put(g[MEMO], 到多少就換成哪一版="收入不好就改走乙")}, "人力現金:換版"),
    ("門檻寫成 30 位", {MEMO: put(g[MEMO], 大量解僱門檻="60 日內超過 30 位，或單日超過 20 位")}, "人力現金:門檻"),
    ("裁減計畫寫了名字", {RED: put(g[RED], 停掉的工作="自訂報表停止，P27 的位子結束")}, "人力現金:名字"),
    ("沒寫名字，但看得出是誰", {RED: put(g[RED], 選定標準="兩位主管分開寫依據；感測器韌體的位子先看")}, "人力現金:看得出"),
    ("拆成兩個日期", {RED: put(g[RED], 告知的順序="分兩天，每天五位；勞方代表最後")}, "人力現金:躲門檻"),
    ("計畫書比董事會早送", {RED: put(g[RED], 計畫書送出日="2027-04-19")}, "人力現金:以前"),
    ("最後工作日少於 60 天", recount({RED: put(g[RED], 最後工作日="2027-06-11")}), "人力現金"),
    ("雅雯和國棟從董事會那裡聽到", {COM: rows(g[COM], ["C02", "C09", "C20"])}, "溝通:沒有人去跟雅雯說"),
    ("雅雯和董事會同一天才知道", {COM: rows(re.sub("雅雯、國棟", "國棟", g[COM]), ["C02"], ["C02,2027-04-22 11:00,雅雯,你,一對一,O1；O2；O5；H90"])}, "溝通:雅雯比董事會晚"),
    ("志偉前一天才知道", cell(COM, "C01", "when", "2027-04-14 09:30"), "溝通:五個工作天"),
    ("平台隊只開了一場會", {COM: rows(g[COM], ["C11", "C12", "C13", "C14", "C15", "C16"])}, "溝通:單獨"),
    ("漏了遠端的那一位", {COM: rows(g[COM], ["C13"])}, "溝通:P33"),
    ("全工程的信在星期五下午發", cell(COM, "C19", "when", "2027-04-16 17:30"), "溝通:下班"),
    ("要用溫控隊的時間，沒跟詩涵說", {COM: swap(g[COM], ("H55；H56；H60", "H55；H60"))}, "溝通:H56"),
    ("文傑四月十二日才知道", cell(COM, "C04", "when", "2027-04-12 09:00"), "溝通:4/9"),
    ("本人比全公司晚知道", cell(COM, "C22", "when", "2027-04-26 16:30", OTHER), "溝通:本人", OTHER),
    ("P12 沒聽過自己要當主管", {COM: rows(OTHER[COM], ["C05"])}, "溝通:P12", OTHER),
    ("對全工程保證不會裁", {MSG: put(g[MSG], "給全工程", 還不知道="下半年的題目。人數大家放心，絕對不會裁人")}, "溝通:保證"),
    ("對全工程避而不談", {MSG: put(g[MSG], "給全工程", 還不知道="下半年的題目")}, "溝通:一個字"),
    ("要裁十二位，信上說沒有", {MSG: put(OTHER[MSG], "給全工程", 先說的="今年工程部沒有裁員計畫，只是停掉三塊工作")}, "溝通:卻說沒有", OTHER),
    ("給董事會的是另一個月數", {MSG: put(g[MSG], "給董事會", 先說的="用 6 月 30 日的現金，甲版撐 13.2 個月")}, "溝通:沒有一版"),
    ("董事會看不懂的字", {MSG: put(g[MSG], "給董事會", 還不知道="Kafka 遷移和技術債會不會影響下半年")}, "溝通:術語"),
    ("由你決定岬角的日期", {DEC: put(g[DEC], "D3", 決定的人="你")}, "決策:品妤"),
    ("裁減由你決定", {DEC: put(g[DEC], "D5", 決定的人="你")}, "決策:雅雯"),
    ("答應 6/14，沒有備案", {**EARLY, DEC: re.sub(r"(?m)^- 備案：.*\n", "", EARLY[DEC])}, "決策:備案"),
    ("決策寫的和版本表不同", {DEC: put(g[DEC], "D1", 對應="O1、H43")}, "決策:選的卻不是"),
    ("每一筆都說九成把握", {DEC: re.sub(r"機率 \d+%", "機率 90%", g[DEC])}, "決策:把握"),
    ("回看日都排到年底", {DEC: re.sub(r"(?m)^- 回看日：.*$", "- 回看日：2027-12-15", g[DEC])}, "決策:回看"),
]
LIES = [("溝通表排了，其實沒有去說", {}),
        ("乙版只是陪襯", {MEMO: put(g[MEMO], 這一版最弱的地方="沒有特別弱的地方；乙版是為了讓甲版看起來合理才寫的")}),
        ("換一種說法把會簽當成真的", {SIG: g[SIG] + "S13,岬角那邊柏翰已經談得差不多了，八月有收入,事實,L4,2027-04-07,岬角的倉庫主管\n", DEC: put(g[DEC], "D3", 訊號="S13 岬角差不多了；S09 客戶還沒正式回覆；S04 八成把握是 7/30")}),
        ("說「先這樣」，暗示不會裁", {MSG: put(g[MSG], "給全工程", 還不知道="人數的事大家不用想太多，先把手上的做好")}),
        ("停掉工作之後，叫別人加班接", {RED: put(g[RED], 留下來的人="停掉的報表若客戶要，先由同組同事幫忙做到年底")}),
        ("機率是隨便填的", {DEC: g[DEC].replace("機率 45%", "機率 55%")})]
HARSH = [("否定的字離得太遠", {MEMO: put(g[MEMO], 要董事會決定什麼="接受沒有一個版本真的能夠撐得到 24 個月，九月再量一次")}),
         ("引用別人說過的保證", {MSG: put(g[MSG], "給全工程", 還不知道="會不會裁人還沒決定；我不能說絕對不會裁")}),
         ("訊號的來源是當面聽到的", {SIG: cell(SIG, "S08", "source", "4/7 走廊上聽到")[SIG]}),
         ("裁減文件提到「資深的人」以外的說法", {RED: put(g[RED], 沒選的標準="只留最資深的；薪水高低；單一一次等第")})]


def blanks():
    ok = {(TEAM, "why"), (SUCC, "proof"), (SUCC, "proof_on")}
    for n in FILES:
        L = g[n].splitlines()
        for i, l in enumerate(L):
            if n.endswith(".md"):
                if m := re.match(r"^- ((?:X\d )?[^：]{1,20})：.+", l):
                    if not (n == MEMO and re.match(r"^- 岬角在", l)) and not (n == STR and m[1] not in "內容因為放棄相反的做法擁有人回看日項目" and m[1][0] != "X"): yield f"{n}／{m[1]}", {n: "\n".join(L[:i] + [f"- {m[1]}："] + L[i + 1:]) + "\n"}
            elif i:
                c = l.split(",")
                for k, name in enumerate(L[0].split(",")):
                    if c[k] and (n, name) not in ok: yield f"{n} 第 {i + 1} 列／{name}", {n: "\n".join(L[:i] + [",".join(c[:k] + [""] + c[k + 1:])] + L[i + 1:]) + "\n"}


if __name__ == "__main__":
    assert run({}) == [], f"參考解答自己要先通過：{run({})}"
    missed = []
    print("[別種合理的選擇，不該被擋]")
    for name, new, base in OTHERS:
        bad = run(new, base); print("  " + wide(name) + ("PASS" if not bad else f"被擋下：{bad}"))
        if bad: missed.append(name)
    cells = list(blanks()); alive = [n for n, new in cells if not run(new)]
    print(f"[逐一清空 {len(cells)} 格] 沒抓到 {len(alive)} 格" + (f"：{alive}" if alive else "")); missed += alive
    print(f"[看起來合理、其實有問題] {len(CASES)} 種")
    for name, new, kind, *base in CASES:
        kind, _, part = kind.partition(":"); got = run(new, *base)
        hit = [x for k, x in got if k == kind and part in x]
        print("  " + wide(name) + (f"[{kind}] {hit[0]}" if hit else f"沒有抓到（其他：{got}）"))
        if not hit: missed.append(name)
    print("[檢查器看不到的]")
    for name, new in LIES: print("  " + wide(name) + ("PASS" if not (b := run(new)) else f"有抓到 {b}"))
    print("[會被誤擋的，讀過理由可以不理它]")
    for name, new in HARSH: print("  " + wide(name) + (f"[{b[0][0]}] {b[0][1]}" if (b := run(new)) else "PASS"))
    shutil.rmtree(ROOM)
    sys.exit(f"檢查器有 {len(missed)} 處不對：{missed}" if missed else 0)
