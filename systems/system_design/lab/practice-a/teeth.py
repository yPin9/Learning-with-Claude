"""把參考解答一次弄壞一處，看 check.py 會不會變紅，而且紅在對的地方。"""
import contextlib
import io
import re
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [".", "practice-a"]
from check import check

GOOD = Path("practice-a/solution.md").read_text(encoding="utf-8")


def bad(text):
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        p = Path(d) / "x.md"; p.write_text(text, encoding="utf-8"); r = check(p)
        return r.bad or ([] if r.checked else ["沒有檢查到任何項目"])


def swap(a, b):
    assert GOOD.count(a) >= 1, f"參考解答裡找不到：{a}"        # 沒弄壞到東西，就不能算測過
    return GOOD.replace(a, b, 1)


def drop(start): return re.sub(rf"^\| {re.escape(start)} .*\n", "", GOOD, count=1, flags=re.M)


CASES = [   # (弄壞什麼, 弄壞後的文件, 訊息裡一定要有的字)
    ("刪掉 E6 的處置", drop("E6 | 要問"), "E6 要剛好有一列處置"),
    ("引用不存在的訪談 S06-A1", swap("| S05-A1；半天我猜的 |", "| S06-A1；半天我猜的 |"), "S06-A1"),
    ("引用不存在的現況 N19", swap("（N5），連最低值", "（N19），連最低值"), "N19"),
    ("G2 的算式忘了乘 15%", swap("× 8 ÷ 30 × 15% ÷ 3600 | 401", "× 8 ÷ 30 ÷ 3600 | 401"), "G2 的算式算出"),
    ("G2 算式和答案一起漏掉檔期倍數", swap("(600萬 × 4 ＋ 300萬 × 5) × 8 ÷ 30 × 15% ÷ 3600 | 401 | 433 | 549", "(600萬 ＋ 300萬) × 8 ÷ 30 × 15% ÷ 3600 | 90 | 100 | 120"), "G2 和案例數字差超過"),
    ("G3 只給一個數字，三格都填 62.5", swap("| 42 | 62.5 | 104 |", "| 62.5 | 62.5 | 62.5 |"), "G3 的範圍"),
    ("G4 沒寫拿來排除什麼", swap("| 只給「一次查一件」的 API |", "|  |"), "G4 沒寫拿來排除什麼"),
    ("貨款降成三級", swap("| 代收貨款對帳報表 | 一級 |", "| 代收貨款對帳報表 | 三級 |"), "貨款應該有一列是一級"),
    ("E2 改寫成「盡快更新」", swap("物流商可取得的狀態，95% 在 5 分鐘內可由 API 查得，每 5 分鐘計算一次", "物流商有新狀態時，我方會盡快更新到系統中"), "E2 改寫之後還是沒有數字"),
    ("E8 要問，但沒說問哪一題", swap("| QS4、M4 |", "| QS4 |"), "E8 寫了要問"),
    ("E10 直接接受", swap("| E10 | 要問 | 待算。", "| E10 | 接受 | 同意。"), "E10"),
    ("M2 兩種答案的後續一樣", swap("有人看才問：現在的單件查詢夠用，四月不必多做", "全部問：四月前要有批次或「只給有變動的」查法"), "M2 兩種答案"),
    ("多問一題，變成六題", swap("| W1 | 雅筑、阿倫 |", "| M6 | Morris | 你們用哪一種程式語言？ | 提供範例 | 不提供 | 1/15 | E3 |\n| W1 | 雅筑、阿倫 |"), "要剛好 5 個"),
    ("四條都說會改變架構", GOOD.rstrip() + "\n| E8 | 單一可用區 | 99% | Ch 23 |\n", "剛好 3 條"),
    ("空檔案", "# 還沒寫\n", "沒有檢查到")]
BLIND = [
    ("把 E8 對到不相干的 S02-A1", swap("| QS4、M4 |", "| QS4、M4、S02-A1 |")),
    ("QS7 的回應改成「待確認筆數用已配送未簽收推估」", swap("沒收齊的物流商另外標明「資料只到幾點」，不混進合計", "待確認筆數用「已配送未簽收」推估")),
    ("QS1 的碼錶改從我們收到檔案開始", swap("物流商標示的可取得時間，到 API 第一次能回傳的時間", "匯入器讀到檔案的時間，到寫完資料庫的時間"))]


def main():
    assert not bad(GOOD), "參考解答本身就沒過"
    miss = 0
    for name, text, want in CASES:
        hit = any(want in b for b in bad(text)); miss += not hit; print(f"  {'變紅' if hit else '漏掉！'}  {name}")
    for name, text in BLIND: print(f"  {'變紅' if bad(text) else '看不到'}  {name}")
    print(f"該變紅的 {len(CASES)} 項，漏掉 {miss} 項"); return bool(miss)


if __name__ == "__main__": sys.exit(main())
