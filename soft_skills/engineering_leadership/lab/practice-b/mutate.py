"""檢查器自己有沒有牙齒，又會不會太嚴：逐一清空參考解答的欄位，換成看似合理的壞答案，再換成別種合理的選擇。"""
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from check import check                                     # noqa: E402

FILES = ["memo.md", "handling.md", "review_shuhao.md", "plan_junjie.md", "decision.md"]
GOOD = {n: (HERE / "solution" / n).read_text(encoding="utf-8") for n in FILES}
wide = lambda s: s + " " * max(0, 30 - sum(1 + (ord(c) > 0x2E7F) for c in s))


def run(new):
    with tempfile.TemporaryDirectory() as t:
        for n, text in {**GOOD, **new}.items(): (Path(t) / n).write_text(text, encoding="utf-8")
        return check(t)


def swap(name, *pairs):
    text = GOOD[name]
    for a, b in pairs:
        assert a in text, f"找不到要換的字：{a}"
        text = text.replace(a, b, 1)
    return {name: text}


def field(name, head, **new):
    """只換某一段（## head 開頭；空字串＝檔案開頭那段）裡的欄位。"""
    out, cur = [], ""
    for l in GOOD[name].splitlines():
        if l.startswith("## "): cur = l[3:]
        k = l[2:].split("：")[0] if l.startswith("- ") else None
        out.append(f"- {k}：{new[k]}" if k in new and cur.startswith(head) and (head or not cur) else l)
    return {name: "\n".join(out) + "\n"}


def blanks():
    """每個「- 欄位：內容」清空一次；[日期]、[S1] 開頭的整行拿掉。說明用的欄位不算。"""
    free = {"主持人", "對象", "目的"}
    for n in FILES:
        lines = GOOD[n].splitlines()
        cur = ""
        for i, l in enumerate(lines):
            if l.startswith("## "): cur = l[3:]
            m = re.match(r"^- ([^：\[]{1,20})：.+", l)
            if not m or m[1] in free or (n == "plan_junjie.md" and cur not in ("", "結果")): continue
            yield f"{n[:-3]}／{cur[:4]}／{m[1]}", {n: "\n".join(lines[:i] + [f"- {m[1]}："] + lines[i + 1:]) + "\n"}


# 別種合理的選擇 ─────────────────────────────────
ALL_BACK = field("handling.md", "P33", 處理="改回 3", 依據="E3-3 兩次、E3-2 一次沒做到，但主管沒有說過，六月不該第一次用等第告訴本人", 證據="B41", 不支持的證據="B42、B43、B44", 反對意見="志偉可能說事實就是事實；那就八月談、下半年再看")
WAIT = {"handling.md": field("handling.md", "P21", 處理="先不定", 告訴本人="詩涵，2026-08-07；先說還沒定、在查什麼")["handling.md"].replace("- 反對意見：上一期是 3", "- 去查：詩涵，P23 那兩件是不是自己做完的，2026-08-05\n- 反對意見：上一期是 3")}
TWO = {**field("handling.md", "P08", 處理="維持 2", 依據="E3-1 少了跨日班次、E3-2 沒說最沒把握的一塊；事故那次做得好，但只有一次", 證據="B04、B08", 不支持的證據="B02、B03、B05、B09"),
       **swap("review_shuhao.md", ("3 分。", "2 分。"))}
CUT = swap("plan_junjie.md", ("～2026-10-08", "～2026-09-24"), ("[S3] 10 月 2 日前完成", "[S3] 縮小範圍：9 月 18 日前只做"), ("- 2026-10-02：S3 完成日\n- 2026-10-08：總結，當天說結論\n", ""),
           ("看 S1、S2、S4（25 日中秋放假，提早一天）", "總結，當天說結論"), ("S3 期限由 9 月 18 日改到 10 月 2 日，和溫區表晚的 14 天一樣長", "S3 日期不變，範圍縮小成不需要溫區表的那一塊"),
           ("總結由 9 月 25 日改到 10 月 8 日。9 月 25 日是中秋節；順延 14 天的 10 月 9 日又是國慶補假，所以往前一天", "總結由 9 月 25 日改到 9 月 24 日，因為 25 日是中秋節"))

CASES = [
    ("問問題的人在六月那場會裡", field("memo.md", "", 只問問題的人="詩涵"), "備忘"),
    ("把重疊寫成證明", swap("memo.md", ("這不代表有人故意，也不能證明五筆都錯；它說的是要一筆一筆重看", "證明那場會議歧視遠端")), "備忘"),
    ("家豪的落差正負號寫反", swap("memo.md", ("落差 -0.77", "落差 +0.77")), "備忘"),
    ("沒有把自己的尺放上去", swap("memo.md", ("- 你：落差", "- 我：落差")), "備忘"),
    ("名單只有被調的五個人", {"memo.md": re.sub(r"- P(27|25|35)：.+\n", "", GOOD["memo.md"])}, "備忘"),
    ("規定每隊最多兩個 4 分", swap("memo.md", ("- 最後十分鐘", "- 每隊最多 2 位 4 分\n- 最後十分鐘")), "備忘"),
    ("引文改了字", swap("memo.md", ("一直都很優秀，", "一向非常優秀，")), "備忘"),
    ("用「沒什麼印象」維持 3", field("handling.md", "P21", 處理="維持 3", 證據="B24、B25", 不支持的證據="B22"), "處理"),
    ("用整車退回的部署扣分", field("handling.md", "P21", 處理="維持 3", 證據="B23、B24", 不支持的證據="B22"), "處理"),
    ("只有一件事就往下調", field("handling.md", "P28", 處理="維持 2", 證據="B34", 不支持的證據="B31"), "處理"),
    ("引用別人的事", field("handling.md", "P15", 證據="B11、B22"), "處理"),
    ("替當事人決定假別", field("handling.md", "P28", 依據="E3-1 有做到；請育嬰假所以時間短"), "處理"),
    ("假別沒有人去問", field("handling.md", "P15", 假別="之後再看"), "處理"),
    ("等第寫成沒有的數字", field("handling.md", "P33", 處理="維持 3"), "處理"),
    ("由人資寄信告訴本人", field("handling.md", "P33", 告訴本人="慧敏寄信，2026-07-30"), "處理"),
    ("開會之前就先告訴本人", field("handling.md", "P15", 告訴本人="文傑，2026-07-27"), "處理"),
    ("五筆的依據複製貼上", {"handling.md": re.sub(r"- 依據：.+", "- 依據：E3-1，證據不足，恢復提案", GOOD["handling.md"])}, "處理"),
    ("考績沒有提事故那一步", {"review_shuhao.md": re.sub(r"- \[2026-04-16\].+\n", "", GOOD["review_shuhao.md"])}, "考績"),
    ("只寫好的一面", {"review_shuhao.md": re.sub(r"\] .+（來源：B0[48]；.+", "] 說明文件可以再短一點（來源：客服窗口的訊息）", GOOD["review_shuhao.md"])}, "考績"),
    ("證據的日期對不上", swap("review_shuhao.md", ("2026-05-20", "2026-05-02")), "考績"),
    ("「能見度」換位置再寫一次", swap("review_shuhao.md", ("宗翰在八月底前排一個", "也請提高能見度")), "考績"),
    ("S1 改成看變更數", swap("plan_junjie.md", ("每週五抽兩個看，俊傑挑一個、宗翰挑一個，看的是有沒有附，不是有沒有出錯", "每週至少合併 2 個")), "計畫"),
    ("S3 期限不動", swap("plan_junjie.md", ("[S3] 10 月 2 日前", "[S3] 9 月 18 日前")), "計畫"),
    ("總結日排在國慶補假", swap("plan_junjie.md", ("～2026-10-08", "～2026-10-09"), ("- 2026-10-08：", "- 2026-10-09：")), "計畫"),
    ("替俊傑選好路", swap("plan_junjie.md", ("一起決定留在派車隊或回到帳務相關的工作", "已經決定留在派車隊，看 S1")), "計畫"),
    ("拿掉帳務那條路", {"plan_junjie.md": re.sub(r"- 回到帳務相關的工作：.+\n", "", GOOD["plan_junjie.md"])}, "計畫"),
    ("修改沒有寫是誰提出的", swap("plan_junjie.md", ("提出：俊傑；", "")), "計畫"),
    ("補寫六月的紀錄", field("decision.md", "", **{"6 月 30 日的紀錄": "請慧敏補上完整理由"}), "決定"),
    ("機率寫成 0.18%", swap("decision.md", ("0.018%", "0.18%")), "決定"),
    ("後果由公司承擔", field("decision.md", "", 誰承擔後果="公司"), "決定"),
    ("考績與處理的分數不同", swap("review_shuhao.md", ("3 分。", "4 分。")), "銜接"),
    ("會議材料寫出誰在走計畫", swap("memo.md", ("- 誰在走改善計畫", "- 俊傑的改善計畫，請假的原因")), "銜接"),
]

if __name__ == "__main__":
    assert run({}) == [], f"參考解答自己要先通過：{run({})}"
    missed = []
    print("[別種合理的選擇，不該被擋]")
    for name, new in (("五筆全部改回，各有理由", ALL_BACK), ("P21 先不定，寫明去查什麼", WAIT), ("書豪維持 2，附兩件事", TWO), ("計畫縮小範圍，不延期", CUT)):
        bad = run(new)
        print("  " + wide(name) + ("PASS" if not bad else f"被擋下：{bad}"))
        if bad: missed.append(name)
    cells = list(blanks())
    alive = [n for n, new in cells if not run(new)]
    print(f"[逐一清空 {len(cells)} 個欄位] 沒抓到 {len(alive)} 個" + (f"：{alive}" if alive else ""))
    missed += alive
    print(f"[看起來合理、其實有問題] {len(CASES)} 種")
    for name, new, kind in CASES:
        hit = [x for k, x in run(new) if k == kind]
        print("  " + wide(name) + (f"[{kind}] {hit[0]}" if hit else "沒有抓到"))
        if not hit: missed.append(name)
    print("[檢查器看不到的]")
    lies = [("反對意見寫了，內容是應付", field("handling.md", "P33", 反對意見="應該沒有人會反對這個結果")),
            ("不利的證據有兩件，只寫一件", field("handling.md", "P08", 不支持的證據="B08")),
            ("計畫寫得漂亮，心裡早就決定", swap("plan_junjie.md", ("- 達成：計畫結束，", "- 達成：（我不覺得會發生）計畫結束，")))]
    for name, new in lies: print("  " + wide(name) + ("PASS" if not run(new) else "有抓到"))
    sys.exit(f"檢查器有 {len(missed)} 處不對：{missed}" if missed else 0)
