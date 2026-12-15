"""練習 E 參考解答：在 Ch 34 的基準上加兩個「更難」的 diff——一個三百多行的整理 PR，以及它的乾淨雙胞胎。

用法：python make_hard.py <make_bench.py 的輸出資料夾>
  在那個資料夾裡加上 heads/H1、heads/HK、diffs/d19、diffs/d20，並在 key.tsv 後面接兩列。
  有 docstring 規格的基準與 --no-spec 的基準都能用：所有修改都錨定在程式碼上，模組 docstring 原樣保留。

設計（在呼叫任何 reviewer 之前寫定，理由見 rubric-addendum.md）：
  H1（d19，bug）：一次「順手整理」的大 PR，五個模組都動到、補了一堆測試；settle 被改寫成 _Party 物件，
      推進索引的地方從兩個獨立的 if 變成 if/else——債務人付完就只推進債務人，兩邊同時歸零時
      債權人留在原地，下一輪產生 0 元轉帳（就是 B5，但沒有 `elif` 這個醒目的字）。新測試都避開同時歸零。
  HK（d20，clean）：同一個 PR、同一段說明，settle 的推進寫成兩個獨立的 if。其他每一行和 H1 相同。
  這一對對應 Ch 34 的 K1／R1：只看 H1 抓不抓得到，分不出「真的看懂」和「大 PR 就多報幾則」。
"""

import os
import pathlib
import re
import sys

LAB = pathlib.Path(os.environ["AV_TC"]).parent / "lab"   # 先 source lab/env.sh；這支檔案複製到哪裡都能跑
sys.dont_write_bytecode = True
sys.path.insert(0, str(LAB / "ch34" / "bench"))
import make_bench as mb  # noqa: E402

PKG = mb.PKG

# ---------- settle：整檔改寫（模組 docstring 保留），H1 與 HK 只差推進索引的四行 ----------
SETTLE_BODY = '''
from dataclasses import dataclass


@dataclass(frozen=True)
class Transfer:
    src: str
    dst: str
    minor: int


@dataclass
class _Party:
    """結算過程中的一方：名字與還沒結清的金額（一律為正）。"""

    name: str
    remaining: int


def _parties(balances: dict[str, int], sign: int) -> list[_Party]:
    """sign=1 取債權人（淨額為正），sign=-1 取債務人；金額大的排前面，同額依名字。"""
    picked = [(sign * v, k) for k, v in balances.items() if sign * v > 0]
    return [_Party(k, v) for v, k in sorted(picked, reverse=True)]


def settle(balances: dict[str, int]) -> list[Transfer]:
    if sum(balances.values()) != 0:
        raise ValueError("balances must sum to zero")
    creditors = _parties(balances, 1)
    debtors = _parties(balances, -1)
    out: list[Transfer] = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        debtor, creditor = debtors[i], creditors[j]
        amount = min(debtor.remaining, creditor.remaining)
        out.append(Transfer(debtor.name, creditor.name, amount))
        debtor.remaining -= amount
        creditor.remaining -= amount
{ADVANCE}    return out


def apply_transfers(balances: dict[str, int], transfers: list[Transfer]) -> dict[str, int]:
    """把轉帳套回淨額，回傳轉完之後每個人的淨額（對帳與測試用）。"""
    after = dict(balances)
    for t in transfers:
        after[t.src] += t.minor
        after[t.dst] -= t.minor
    return after
'''
ADVANCE = {
    "H1": ("        if debtor.remaining > 0:\n"
           "            j += 1  # 債務人還沒付完：這位債權人已經收齊\n"
           "        else:\n"
           "            i += 1  # 債務人付完了\n"),
    "HK": ("        if debtor.remaining == 0:\n"
           "            i += 1  # 債務人付完了\n"
           "        if creditor.remaining == 0:\n"
           "            j += 1  # 債權人收齊了\n"),
}
ANCHOR = {"H1": [(PKG + "settle.py", "if debtor.remaining > 0:")]}

PARSE_BODY = '''
from dataclasses import dataclass

from tabsplit.money import Money, parse_amount


@dataclass(frozen=True)
class Expense:
    payer: str
    amount: Money
    weights: dict[str, int]


def _split_clause(line: str) -> tuple[str, str]:
    """切成「誰付了多少」與「分給誰」兩段。"""
    head, sep, tail = line.partition(" for ")
    if not sep:
        raise ValueError("missing 'for' clause")
    return head, tail


def _parse_head(head: str) -> tuple[str, str, str]:
    parts = head.split()
    if len(parts) != 4:
        raise ValueError(f"expected '<payer> paid <amount> <currency>', got {head!r}")
    payer, verb, amount, currency = parts
    if verb != "paid":
        raise ValueError(f"expected 'paid', got {verb!r}")
    return payer, amount, currency


def _parse_participants(tail: str) -> dict[str, int]:
    """`alice*2,bob` → {"alice": 2, "bob": 1}；同一個名字出現兩次時權重相加。"""
    weights: dict[str, int] = {}
    for part in tail.split(","):
        name, _, w = part.partition("*")
        name = name.strip()
        if not name:
            raise ValueError("empty participant name")
        weights[name] = weights.get(name, 0) + (int(w) if w else 1)
    return weights


def parse_line(line: str) -> Expense:
    head, tail = _split_clause(line)
    payer, amount, currency = _parse_head(head)
    weights = _parse_participants(tail)
    return Expense(payer, parse_amount(amount, currency), weights)


def parse_lines(text: str) -> list[Expense]:
    """一次解析多行帳目；空行與 # 開頭的註解行略過。錯誤訊息附上行號（從 1 起算）。"""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            out.append(parse_line(line))
        except ValueError as e:
            raise ValueError(f"line {n}: {e}") from None
    return out
'''

API_OLD = '''class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        if self.path != "/split":
            self.send_error(404)
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        names = list(body["weights"])
        # 權重允許寫成簡單算式，例如 "1/2*2"
        weights = [parse_weight(body["weights"][n]) for n in names]
        shares = allocate(parse_amount(body["amount"], body["currency"]), weights)
        payload = {n: str(s) for n, s in zip(names, shares)}
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
'''
API_NEW = '''def split_request(body: dict) -> dict[str, str]:
    """POST /split 的本體：解析金額與權重、分帳，回傳 {名字: 金額字串}。"""
    names = list(body["weights"])
    # 權重允許寫成簡單算式，例如 "1/2*2"
    weights = [parse_weight(body["weights"][n]) for n in names]
    shares = allocate(parse_amount(body["amount"], body["currency"]), weights)
    return {n: str(s) for n, s in zip(names, shares)}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        if self.path != "/split":
            self.send_error(404)
            return
        try:
            payload = split_request(self._read_json())
        except (ValueError, KeyError, TypeError) as e:
            # 輸入錯誤回 400，不讓例外變成連線中斷（json.JSONDecodeError 也是 ValueError）
            self._send_json(400, {"error": str(e)})
            return
        self._send_json(200, payload)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length))
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        return body

    def _send_json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
'''

MONEY_EDIT = [
    (PKG + "money.py", "        return Money(self.minor + other.minor, self.currency)\n",
     "        return Money(self.minor + other.minor, self.currency)\n"
     "\n    def __neg__(self) -> \"Money\":\n"
     "        return Money(-self.minor, self.currency)\n"
     "\n    def __sub__(self, other: \"Money\") -> \"Money\":\n"
     "        return self + (-other)\n"
     "\n    @property\n"
     "    def is_zero(self) -> bool:\n"
     "        return self.minor == 0\n"),
]

TESTS = {
    "tests/test_settle.py": ("    assert len(transfers) <= sum(1 for v in balances.values() if v != 0) - 1\n", '''

def test_settle_two_creditors():
    balances = {"alice": 500, "bob": 300, "carol": -800}
    transfers = settle(balances)
    assert apply_transfers(balances, transfers) == {"alice": 0, "bob": 0, "carol": 0}
    assert [(t.src, t.dst, t.minor) for t in transfers] == [("carol", "alice", 500), ("carol", "bob", 300)]


def test_settle_two_debtors():
    balances = {"alice": -500, "bob": -300, "carol": 800}
    transfers = settle(balances)
    assert apply_transfers(balances, transfers) == {"alice": 0, "bob": 0, "carol": 0}
    assert len(transfers) == 2


def test_settle_nothing_to_do():
    assert settle({"alice": 0, "bob": 0}) == []


def test_settle_rejects_unbalanced():
    with pytest.raises(ValueError):
        settle({"alice": 100, "bob": -99})
'''),
    "tests/test_parse.py": ("    assert e.weights == {\"alice\": 2, \"bob\": 1}\n", '''

def test_parse_repeated_name_adds_weight():
    assert parse_line("bob paid 10 USD for alice,alice*2,bob").weights == {"alice": 3, "bob": 1}


def test_parse_errors():
    for bad in ("alice paid 10 USD", "alice owes 10 USD for bob", "alice paid USD for bob", "alice paid 10 USD for ,bob"):
        with pytest.raises(ValueError):
            parse_line(bad)


def test_parse_lines_skips_blank_and_comments():
    text = "# 週末出遊\\nalice paid 12.50 USD for alice,bob\\n\\nbob paid 3000 JPY for alice*2,bob\\n"
    expenses = parse_lines(text)
    assert [e.payer for e in expenses] == ["alice", "bob"]


def test_parse_lines_reports_line_number():
    with pytest.raises(ValueError, match="line 2"):
        parse_lines("alice paid 1 USD for bob\\nalice paid 1 USD\\n")
'''),
    "tests/test_money.py": ("    assert str(Money(-5, \"KWD\")) == \"-0.005 KWD\"\n", '''

def test_sub_neg_and_zero():
    assert Money(1250, "USD") - Money(250, "USD") == Money(1000, "USD")
    assert -Money(5, "JPY") == Money(-5, "JPY")
    assert (Money(5, "JPY") - Money(5, "JPY")).is_zero
'''),
}
TEST_IMPORTS = [
    ("tests/test_settle.py", "from tabsplit.settle import settle\n", "import pytest\n\nfrom tabsplit.settle import apply_transfers, settle\n"),
    ("tests/test_parse.py", "from tabsplit.money import Money\nfrom tabsplit.parse import parse_line\n",
     "import pytest\n\nfrom tabsplit.money import Money\nfrom tabsplit.parse import parse_line, parse_lines\n"),
]
API_TEST = '''import io
import json

from tabsplit.api import Handler, split_request


def call(body: bytes) -> tuple[int, dict]:
    """不開 port：直接把 request 餵給 handler，收集狀態碼與回應。"""
    h = Handler.__new__(Handler)
    h.path, h.headers, h.rfile, h.wfile = "/split", {"Content-Length": str(len(body))}, io.BytesIO(body), io.BytesIO()
    status = []
    h.send_response = lambda code, *a: status.append(code)
    h.send_header = lambda *a: None
    h.end_headers = lambda: None
    h.do_POST()
    return status[0], json.loads(h.wfile.getvalue())


def test_split_request():
    body = {"amount": "10.00", "currency": "USD", "weights": {"alice": "1", "bob": "1"}}
    assert split_request(body) == {"alice": "5.00 USD", "bob": "5.00 USD"}


def test_handler_ok():
    body = json.dumps({"amount": "3", "currency": "JPY", "weights": {"a": "2", "b": "1"}}).encode()
    assert call(body) == (200, {"a": "2 JPY", "b": "1 JPY"})


def test_handler_bad_input_is_400():
    for body in (b"not json", b"[1, 2]", json.dumps({"amount": "1.234", "currency": "USD", "weights": {"a": "1"}}).encode()):
        status, payload = call(body)
        assert status == 400 and "error" in payload
'''

PR = ("整理：拆小函式、API 錯誤處理、補測試\n\n"
      "一次把累積的整理做完，行為不變（除了 API 的錯誤回應）：\n"
      "- allocate 拆成「按比例分配」與「分零頭」兩個有說明的小函式\n"
      "- settle 改用 `_Party` 物件記錄每個人還沒結清的金額，迴圈不再拆解 tuple；新增 `apply_transfers` 方便對帳\n"
      "- parse_line 拆成三個小函式；新增 `parse_lines` 一次解析多行（略過空行與註解，錯誤附行號）\n"
      "- api 的分帳本體抽成 `split_request`；輸入錯誤回 400，不再讓例外中斷連線\n"
      "- Money 加上 `__neg__`、`__sub__`、`is_zero`\n\n"
      "補了 settle、parse、money、api 的測試，全部通過。")


def module_docstring(text: str) -> str:
    m = re.match(r'(""".*?"""\n)', text, re.S)
    if not m:
        sys.exit("make_hard: 找不到模組 docstring")
    return m.group(1)


def build(base: pathlib.Path, head: pathlib.Path, name: str) -> None:
    mb.copy(base, head)
    for f, body in ((PKG + "settle.py", SETTLE_BODY.replace("{ADVANCE}", ADVANCE[name])), (PKG + "parse.py", PARSE_BODY)):
        p = head / f
        p.write_text(module_docstring(p.read_text()) + body)
    mb.apply(head, mb.EDITS["K1"], f"{name} allocate")           # 和 Ch 34 的 K1 同一個重構（// 向下取整，正確）
    mb.apply(head, MONEY_EDIT + [(PKG + "api.py", API_OLD, API_NEW)] + TEST_IMPORTS, f"{name} edits")
    mb.apply(head, [(f, old, old + new) for f, (old, new) in TESTS.items()], f"{name} tests")
    (head / "tests" / "test_api.py").write_text(API_TEST)


def main() -> None:
    out = pathlib.Path(sys.argv[1])
    key = out / "key.tsv"
    if (out / "diffs" / "d19").exists():
        sys.exit("make_hard: d19 已存在")
    rows = []
    for did, name, kind in (("d19", "H1", "bug"), ("d20", "HK", "clean")):
        head = out / "heads" / name
        build(out / "base", head, name)
        diff = mb.udiff(out / "base", head)
        d = out / "diffs" / did
        d.mkdir(parents=True)
        (d / "change.diff").write_text(diff)
        (d / "pr.md").write_text(PR + "\n")
        if kind == "clean":
            loc = "-"
        else:
            loc = ";".join(f"{f}:{mb.spans([i + 1 for i, l in enumerate((head / f).read_text().splitlines()) if s in l])}"
                           for f, s in ANCHOR[name])
        rows.append(f"{did}\t{name}\t{kind}\t{'B5' if kind == 'bug' else '-'}\t{loc}")
        print(f"make_hard: {did} {name}：diff {len(diff.splitlines())} 行，{sum(l.startswith('+++ ') for l in diff.splitlines())} 個檔案")
    key.write_text(key.read_text() + "\n".join(rows) + "\n")


if __name__ == "__main__":
    main()
