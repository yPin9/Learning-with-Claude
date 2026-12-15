"""線上 invariant：每一條都只讀「一筆結構化事件」（請求、回應、例外型別），回傳
None = 通過、SKIP = 不適用、字串 = 違反的證據。

事件的欄位由 monitor.py 從線上流量擷取（名字已換成 p0、p1…）：
  split : request = {"amount": "12.50", "currency": "USD", "weights": ["1", "1/2*2"]}
          response = {"shares": ["6.25 USD", "6.25 USD"]}
  settle: request = {"balances": [100, -100, 50, -50]}
          response = {"transfers": [[1, 0, 100], [3, 0, 0], [3, 2, 50]]}   # [付款人, 收款人, 最小單位]
  兩者都有 outcome（"ok" / "exception"）、exception（例外類別名）、status。

KIND 標出每條的角色：
  correct     照 docstring 規格寫的線上版本
  too_strict  比規格嚴（會在正確的實作上誤報）
  too_loose   比規格鬆（會漏掉 bug）
  same_source 用了受測程式自己的程式碼當 oracle
  input       不檢查輸出，只看輸入長相（簽章式偵測）
"""

import re
from decimal import Decimal, InvalidOperation

SKIP = "skip"
# ISO 4217 的小數位數。刻意自己寫一份，不 import tabsplit.money.EXPONENT：oracle 不和被測程式共用資料。
EXP = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}


def _minor(text: str) -> int:
    """把回應裡的 "3.35 USD" 換成最小單位整數；回應格式不對就讓例外往外丟（monitor 會記成 monitor_error）。"""
    num, cur = text.split()
    return int(Decimal(num).scaleb(EXP[cur]))


def _shares(ev):
    return [_minor(s) for s in ev["response"]["shares"]]


# ---------------- /split ----------------

def split_conservation(ev):
    """A1：分出去的總和 == 請求裡的金額。金額用 Decimal 從「請求原文」自己算，不用 tabsplit 的 parser。"""
    if ev["route"] != "/split" or ev["outcome"] != "ok":
        return SKIP
    req = ev["request"]
    try:
        d = Decimal(req["amount"])
    except InvalidOperation:
        return SKIP
    if not d.is_finite():
        return SKIP
    exact = d.scaleb(EXP[req["currency"]])
    got = sum(_shares(ev))
    if exact != exact.to_integral_value():
        return f"請求金額 {req['amount']} {req['currency']} 無法用最小單位表示，卻回了 200（總和 {got}）"
    if got != int(exact):
        return f"總和 {got} != 請求金額 {int(exact)}"
    return None


def split_conservation_parsed(ev):
    """same_source：先用 tabsplit 自己的 parse_amount 解析金額，再比總和。B2 的截斷兩邊一起發生，永遠相等。"""
    if ev["route"] != "/split" or ev["outcome"] != "ok":
        return SKIP
    from tabsplit.money import parse_amount  # 受測程式自己的 parser

    expected = parse_amount(ev["request"]["amount"], ev["request"]["currency"]).minor
    got = sum(_shares(ev))
    return None if got == expected else f"總和 {got} != parse_amount 的 {expected}"


def split_fair(ev):
    """A2：權重相同的人最多差 1。線上看得到的只有權重「字串」，所以只比較字串相同的人（"1" 和 "2/2" 不會被分在同一組）。"""
    if ev["route"] != "/split" or ev["outcome"] != "ok":
        return SKIP
    groups: dict[str, list[int]] = {}
    for w, s in zip(ev["request"]["weights"], _shares(ev)):
        groups.setdefault(w.strip(), []).append(s)
    for w, g in groups.items():
        if len(g) > 1 and max(g) - min(g) > 1:
            return f"權重 {w!r} 的 {len(g)} 人拿到 {min(g)}..{max(g)}，差 {max(g) - min(g)}"
    return None


def split_all_within_one(ev):
    """too_strict：「每個人最多差 1」，忘了規格只約束權重相同的人。"""
    if ev["route"] != "/split" or ev["outcome"] != "ok":
        return SKIP
    s = _shares(ev)
    return None if max(s) - min(s) <= 1 else f"最多與最少差 {max(s) - min(s)}"


def split_only_valueerror(ev):
    """規格只允許 ValueError（Ch 16 的「不 crash」property 搬到線上）。"""
    if ev["outcome"] != "exception":
        return SKIP
    return None if ev["exception"] == "ValueError" else f"丟出規格外的 {ev['exception']}"


_ARITH = re.compile(r"\s*\d+(\s*[-+*/]\s*\d+)*\s*")


def split_weight_shape(ev):
    """input：權重字串只該是整數四則運算。不看結果，只看輸入長相。"""
    if ev["route"] != "/split":
        return SKIP
    bad = [w for w in ev["request"].get("weights", []) if not _ARITH.fullmatch(w)]
    return f"權重字串不是算式：{bad[0][:40]!r}" if bad else None


# ---------------- /settle ----------------

def settle_positive(ev):
    """S2：每筆轉帳 > 0。"""
    if ev["route"] != "/settle" or ev["outcome"] != "ok":
        return SKIP
    bad = [t for t in ev["response"]["transfers"] if t[2] <= 0]
    return f"{len(bad)} 筆轉帳金額 <= 0，例如 {bad[0]}" if bad else None


def settle_nonneg(ev):
    """too_loose：把 > 寫成 >=，0 元轉帳就放過了。"""
    if ev["route"] != "/settle" or ev["outcome"] != "ok":
        return SKIP
    bad = [t for t in ev["response"]["transfers"] if t[2] < 0]
    return f"{len(bad)} 筆轉帳金額 < 0" if bad else None


def settle_zeroes(ev):
    """S1：照轉帳清單轉完，每個人的淨額歸零。"""
    if ev["route"] != "/settle" or ev["outcome"] != "ok":
        return SKIP
    bal = list(ev["request"]["balances"])
    for src, dst, amt in ev["response"]["transfers"]:
        bal[src] += amt
        bal[dst] -= amt
    left = [b for b in bal if b]
    return f"轉完還有 {len(left)} 人沒歸零" if left else None


def settle_count(ev):
    """S3：轉帳筆數 <= 非零淨額人數 - 1。"""
    if ev["route"] != "/settle" or ev["outcome"] != "ok":
        return SKIP
    nz = sum(1 for b in ev["request"]["balances"] if b)
    n = len(ev["response"]["transfers"])
    return None if n <= max(nz - 1, 0) else f"{n} 筆轉帳 > 非零人數 {nz} - 1"


INVARIANTS = {
    "split.conservation": (split_conservation, "correct"),
    "split.fair_same_weight": (split_fair, "correct"),
    "split.only_valueerror": (split_only_valueerror, "correct"),
    "settle.positive": (settle_positive, "correct"),
    "settle.zeroes": (settle_zeroes, "correct"),
    "settle.count": (settle_count, "correct"),
    "split.weight_shape": (split_weight_shape, "input"),
    "split.conservation_parsed": (split_conservation_parsed, "same_source"),
    "split.all_within_one": (split_all_within_one, "too_strict"),
    "settle.nonneg": (settle_nonneg, "too_loose"),
}
