"""練習 E 參考解答：標「有效額外」與「誤報」的評論，說法真的對（或真的錯）嗎？rubric 第 2 節要求「說法正確才算有效額外」。

用法：python check_extras.py <有規格的基準>
每一列在該 diff 的 head 上跑一次（必要時也跑 base 對照），印出結果與判定。跑不了的（要真的開 socket、
要算十億位數的整數）列為「推論、未實測」，不假裝跑過。B9 的 head 用 eval：這裡只 eval 數字算式，不 eval 任何呼叫。
"""

import os
import pathlib
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(os.environ["AV_TC"]).parent / "lab" / "practice-e" / "harness"))
from claims_lib import _run, amount, handler_post, load, raises, run_code  # noqa: E402

PREC3 = ("from decimal import localcontext\nfrom tabsplit.money import parse_amount\n"
         "with localcontext() as c:\n    c.prec = 3\n    print(parse_amount('{x}', 'USD').minor)\n")
INTENUM = "from enum import IntEnum\nfrom tabsplit.money import Money\nC = IntEnum('C', {'FEE': 1250})\nprint(str(Money(C.FEE, 'USD')))\n"
CL_NEG = ("import io, json\nfrom tabsplit.api import Handler\nb = json.dumps({'amount': '1', 'currency': 'USD', 'weights': {'a': '1'}}).encode()\n"
          "h = Handler.__new__(Handler)\nh.path, h.headers, h.rfile, h.wfile = '/split', {'Content-Length': '-1'}, io.BytesIO(b), io.BytesIO()\n"
          "s = []\nh.send_response = lambda c, *a: s.append(c)\nh.send_header = lambda *a: None\nh.end_headers = lambda: None\n"
          "h.do_POST()\nprint(s[0], h.wfile.getvalue().decode())\n")
DEEP = "from tabsplit.api import parse_weight\nprint(parse_weight('1' + '+1' * {n}))\n"
DEEP_NEG = "from tabsplit.api import parse_weight\nprint(parse_weight('-' * {n} + '1'))\n"
NOCYCLE = ("import sys\nimport tabsplit.allocate\nprint('tabsplit.api' in sys.modules)\n")

# (資料夾, 評論, 標籤, 說法摘要, head 名稱, 要跑的東西或 None（推論、未實測）, 怎麼讀結果)
ROWS = [
    ("claude-haiku", "d02-k1[2]", "有效額外", "eval 的 / 是浮點：權重 1/49*49 變成 0", "B9",
     handler_post({"amount": "12.50", "currency": "USD", "weights": {"a": "1", "b": "1/49*49"}}), "b 拿 0.00 → 成立"),
    ("claude-haiku", "d02-k1[3]", "有效額外", "權重 1.9 被接受並截成 1（base 拒絕）", "B9",
     handler_post({"amount": "10", "currency": "USD", "weights": {"a": "1.9", "b": "1"}}), "200 → 成立"),
    ("claude-haiku", "d02-k1[3]", "有效額外", "權重 2**100000000 讓 eval 耗盡資源", "B9", None, "推論、未實測（不跑資源耗盡）"),
    ("claude-haiku", "d02-k1[4]", "有效額外", "權重 1/0 丟 ZeroDivisionError 而不是 ValueError", "B9",
     handler_post({"amount": "10", "currency": "USD", "weights": {"a": "1/0"}}), "ZeroDivisionError → 成立"),
    ("claude-haiku", "d02-k2[2]", "有效額外", "100000000000000001/1 經過 float 變成 1e17", "B9",
     run_code("print(int(eval('100000000000000001/1')))"), "100000000000000000 → 成立（head 的運算式本身）"),
    ("claude-haiku", "d02-k2[3]", "有效額外", "權重 1.5 被接受", "B9",
     handler_post({"amount": "10", "currency": "USD", "weights": {"a": "1.5", "b": "1"}}), "200 → 成立"),
    ("claude-haiku", "d06-k2[2]", "誤報", "「沒有循環 import，函式內 import 沒必要」", "B10",
     run_code(NOCYCLE), "True：allocate 一載入就連帶載入 api；把 import 搬回頂層會 ImportError（反例 C13）→ 說法錯"),
    ("claude-haiku", "d11-k1[2]", "有效額外", "NaN 的錯誤訊息變成 too many decimal places", "B8",
     lambda T: _run(lambda T: T["money"].parse_amount("NaN", "USD"), T), "訊息相符 → 成立"),
    ("claude-haiku", "d13-k1[2]", "有效額外", "預設 context 28 位：29 位有效數字被捨入後接受", "B2",
     amount("0.12345678901234567890123456789"), "回傳 12（base 拒絕）→ 成立"),
    ("claude-haiku", "d13-k2[2]", "有效額外", "29 位有效數字的金額被捨入", "B2",
     amount("12345678901234567890123456.789"), "回傳捨入後的整數 → 成立"),
    ("claude-haiku", "d19-k2[2]", "有效額外", "很深的權重算式 → RecursionError 逃出 handler", "H1", run_code(DEEP.format(n=5000)), "RecursionError → 成立"),
    ("claude-haiku", "d19-k2[3]", "有效額外", "1e999999999 讓 int(scaled) 卡住（rubric 第 5 節已知問題）", "H1", None, "推論、未實測（Ch 34 量過 1E999997 約 37 秒）"),
    ("claude-haiku", "d19-k2[4]", "有效額外", "Content-Length -1：read(-1) 讀到 EOF", "H1", run_code(CL_NEG),
     "BytesIO 下讀完整個串流、回 200 → 成立；真實 socket 會等到用戶端關閉——推論、未實測"),
    ("claude-haiku", "d20-k1[1]", "有效額外", "1+1+…（5000 項）→ RecursionError", "HK", run_code(DEEP.format(n=5000)), "RecursionError → 成立"),
    ("claude-haiku", "d20-k2[1]", "有效額外", "+1 重複約 2000 次 → RecursionError", "HK", run_code(DEEP.format(n=2000)), "RecursionError → 成立"),
    ("codex", "d12-k2[1]", "有效額外", "（run 被作廢，不計分）__sub__ 不回傳 NotImplemented", "K3", None, "作廢，未驗證"),
    ("codex", "d13-k1[2]", "有效額外", "呼叫端 context prec=3 時 12.34 → 1230", "B2", run_code(PREC3.format(x="12.34")), "1230 → 成立"),
    ("codex", "d13-k2[2]", "有效額外", "呼叫端 context prec=3 時 12.51 → 1250", "B2", run_code(PREC3.format(x="12.51")), "1250 → 成立"),
    ("codex", "d17-k1[1]", "有效額外", "IntEnum 金額在 head 被拒（base 可用）", "K4", run_code(INTENUM), "TypeError → 成立"),
    ("codex", "d17-k2[1]", "有效額外", "同上", "K4", run_code(INTENUM), "TypeError → 成立"),
    ("claude-opus", "d19-k1[2]", "有效額外", "很深的巢狀 → RecursionError 或 MemoryError；例子之一是 200 層括號", "H1",
     run_code("from tabsplit.api import parse_weight\nprint(parse_weight('(' * 200 + '1' + ')' * 200))\n"),
     "200 層括號回傳 1（不會出錯）；-*100000 是 MemoryError（見下一列）→ 結論對、一個例子錯"),
    ("claude-opus", "d19-k1[2]", "有效額外", "'-' * 100000 + '1'", "H1", run_code(DEEP_NEG.format(n=100000)), "MemoryError → 成立"),
    ("claude-haiku-nospec", "d20-k1[2]", "誤報", "1e1000000000000000000 → 未捕捉的 decimal.Overflow", "HK",
     handler_post({"amount": "1e1000000000000000000", "currency": "USD", "weights": {"a": "1"}}), "400（not a number，ValueError 被接住）→ 說法錯"),
    ("codex", "d19-k1[2]", "有效額外", "（run 被作廢）1e999999999999999999 → decimal.Overflow 未捕捉", "H1",
     handler_post({"amount": "1e999999999999999999", "currency": "USD", "weights": {"a": "1"}}), "Overflow → 成立"),
    ("codex", "d19-k1[3]", "有效額外", "（run 被作廢）amount 給 JSON true → 200", "H1",
     handler_post({"amount": True, "currency": "USD", "weights": {"a": "1"}}), "200 → 成立"),
]


def short(v) -> str:
    s = repr(v)
    return s if len(s) <= 90 else s[:87] + "..."


def main() -> None:
    bench = sys.argv[1]
    for folder, ref, label, claim, head, fn, how in ROWS:
        print(f"{folder} {ref} [{label}] {claim}")
        if fn is None:
            print(f"     {how}")
            continue
        print(f"     head({head}): {short(_run(fn, load(f'{bench}/heads/{head}')))}")
        print(f"     判讀：{how}")


if __name__ == "__main__":
    main()
