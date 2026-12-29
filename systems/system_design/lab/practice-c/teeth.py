"""把參考解答一次弄壞一處，看 check.py 會不會變紅，而且紅在對的地方。會爆雷，寫完再看。"""
import contextlib
import io
import shutil
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [".", "practice-c"]
import _answers
import feed
import legacy
from check import check

GOOD = Path("practice-c/solution")
A, R, P = "adapter.py", "rules.json", "plan.md"


def bad(*edits):
    """edits：(檔案, [(原本, 換成)])，可以一次動好幾個檔。"""
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        shutil.copytree(GOOD, Path(d) / "x", ignore=shutil.ignore_patterns("__pycache__"))
        for file, pairs in edits:
            p = Path(d) / "x" / file; text = p.read_text(encoding="utf-8")
            for a, b in pairs:
                assert a in text, f"參考解答裡找不到：{a}"        # 沒弄壞到東西，就不能算測過
                text = text.replace(a, b, 1)
            p.write_text(text, encoding="utf-8")
        r = check(Path(d) / "x"); return r.bad or ([] if r.checked else ["沒有檢查到任何項目"])


CASES = [   # (弄壞什麼, 檔案, [(原本, 弄壞)], 訊息裡一定要有的字)
    ("沒有檔尾也照收", A, [('if not lines or not lines[-1].startswith("#END")', "if not lines")], "H01 和舊的不同"),
    ("全形單號沒有轉", A, [('unicodedata.normalize("NFKC", no)', "no")], "H02 和舊的不同"),
    ("測試單號沒有擋", A, [('"TEST": "測試單號", ', "")], "H03 和舊的不同"),
    ("把 PGX 那條當成死的刪掉", A, [('"PGX": "PGX 單號', '"PGQ": "PGX 單號')], "H04 和舊的不同"),
    ("24:10 沒有跨到隔天", A, [("timedelta(days=late)", "timedelta(0)")], "H05 和舊的不同"),
    ("照規格換算時區", A, [("no, raw, ts, _, note, cod = line", "no, raw, ts, zone, note, cod = line"), ("occurred_at=when(ts)", 'occurred_at=(when(ts) + timedelta(hours=8 * (zone == "+00")))')], "H06 和舊的不同"),
    ("小寫代碼不認得", A, [("raw.upper()", "raw")], "H07 和舊的不同"),
    ("拒收算成已送達", A, [('"returned" if code == "D9" and note == "拒收" else ', "")], "H09 和舊的不同"),
    ("更正的列沒有蓋掉前一列", A, [("keep[key] = (i, event)", "keep[key + (i,)] = (i, event)")], "H10 和舊的不同"),
    ("負的代收照收", A, [("max(int(cod), 0)", "int(cod)")], "H11 和舊的不同"),
    ("看不懂的列安靜丟掉", A, [('dropped.append((i, f"格式不對：{e}")); continue', "continue")], "列有下落"),
    ("直接匯入舊匯入器交差", A, [("import unicodedata", "import legacy\nimport unicodedata")], "不可以匯入"),
    ("改了看不懂的代碼，清單沒寫", R, [('"判定": "改正", "誰決定": "宜蓁 2027-01-15"', '"判定": "照舊", "誰決定": "宜蓁 2027-01-15"')], "卻沒有寫「改正」"),
    ("改掉舊行為，沒有人簽名日期", R, [('"誰決定": "宜蓁 2027-01-15"', '"誰決定": "大家同意"')], "要有人名和日期"),
    ("範例沒有用到那條規則", R, [("PG7,d9,", "PG7,D9,")], "沒有用到任何隱藏規則"),
    ("一個範例塞兩條規則", R, [("PG7,d9,", "TEST7,d9,"), ("PG１２,D9,2026-10-05 14:20,+08", "PG１２,d9,2026-10-05 14:20,+08")], "請拆開"),
    ("同一條規則寫兩次", R, [("PG9,D9,2026-10-05 14:20,+08,拒收,480", "TEST1,D9,2026-10-05 14:20,+08,,0")], "是同一條規則"),
    ("企鵝切在大象上線那一週", P, [("| 8 | 2027-03-24", "| 8 | 2027-03-30")], "大象上線前後一週"),
    ("山羌的影子沒跑滿兩週", P, [("| 17 | 2027-05-19", "| 17 | 2027-05-10")], "切換日太早"),
    ("切換的退路沒寫共用紀錄", P, [("；新舊共用同一份「處理過哪些檔」的紀錄", "")], "處理過什麼"),
    ("切換之後才演練退路", P, [("2027-03-17", "2027-04-17")], "演練過"),
    ("停止條件沒有數字", P, [("| 超過 0.5% |", "| 明顯變多 |")], "缺數字"),
    ("重播完成前就刪原始訊息", P, [("| 刪掉胖的那一份 | 2027-06-28", "| 刪掉胖的那一份 | 2027-05-18")], "太早"),
    ("說刪除退得回去", P, [("| 退不回去 | 是 |", "| 從備份還原 | 否 |")], "是單向門"),
    ("影子報告抄舊的數字", P, [("picked_up → unknown | 6 |", "picked_up → unknown | 9 |")], "重算是 6 筆"),
    ("影子其實沒跑，合計填 0", P, [("| 合計比對 | 7,200", "| 合計比對 | 0")], "合計比對"),
    ("空的計畫", P, [(Path(GOOD / P).read_text(encoding="utf-8"), "# 還沒寫\n")], "六家各一列")]
LINES = Path(GOOD / R).read_text(encoding="utf-8").splitlines()
OTHER = [   # 合理但不同的答案，一份都不能擋
    ("看不懂的代碼這次也先照舊", [(A, [('CODES.get(code, "unknown")', 'CODES.get(code, "picked_up")')]), (R, [('"判定": "改正"', '"判定": "照舊"')]), (P, [(next(x for x in Path(GOOD / P).read_text(encoding="utf-8").splitlines() if x.startswith("| 狀態不同：")) + "\n", "")])]),
    ("石虎排在水獺前面", [(P, [("| 水獺店到店 | 10 | 2027-04-12", "| 石虎快遞 | 7 | 2027-04-12"), ("| 石虎快遞 | 7 | 2027-04-19", "| 水獺店到店 | 10 | 2027-04-19")])]),
    ("企鵝只找到 8 條，其他只看 3 家", [(R, [(LINES[i] + "\n", "") for i in (3, 4, 11, 12, 16)] + [(LINES[15] + "\n", LINES[15].rstrip(",") + "\n"), (LINES[17] + "\n", "")])])]
BLIND = [
    ("宜蓁其實沒有被問過", R, [("宜蓁 2027-01-15", "宜蓁 2027-01-16")]),
    ("看不懂率的門檻放到 50%", P, [("| 超過 0.5% |", "| 超過 50% |")]),
    ("負的代收，理由寫「程式這樣寫」", R, [("可能是退款；改成 0 會讓貨款對不起來，問清楚前照舊", "程式這樣寫")])]


def main():
    assert not bad((A, [])), "參考解答本身就沒過"
    for k, run in _answers.ALL.items():        # 檢查用的檔案真的走得到每一條規則
        if _answers.RULES[k][0] == "企鵝冷鏈": assert any(run("企鵝冷鏈", n, x) != legacy.run("企鵝冷鏈", n, x) for n, x in _answers.hidden().items()), k
        else: assert k in _answers.hits(_answers.RULES[k][0], feed.samples()[_answers.RULES[k][0]]), k
    miss = 0
    for name, file, pairs, want in CASES:
        hit = any(want in b for b in bad((file, pairs))); miss += not hit; print(f"  {'變紅' if hit else '漏掉！'}  {name}")
    for name, file, pairs in BLIND: print(f"  {'變紅' if bad((file, pairs)) else '看不到'}  {name}")
    print(f"該變紅的 {len(CASES)} 項，漏掉 {miss} 項"); wrong = 0
    for name, edits in OTHER: b = bad(*edits); wrong += bool(b); print(f"  {'誤擋！' if b else '放行'}  {name}", *b[:2])
    print(f"合理的不同答案 {len(OTHER)} 份，誤擋 {wrong} 份"); return bool(miss or wrong)


if __name__ == "__main__": sys.exit(main())
