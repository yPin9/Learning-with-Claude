"""Ch 44：把 shadow 紀錄裡的每一對回應分類。

仲裁者是規格（allocate.py / money.py 的 docstring 寫成判斷式），不是新版的程式碼——
否則「新版說了算」，新版的回歸會被當成修正吞掉（Ch 20 的分流原則）。

分類（old = 線上舊版，new = 候選版）：
  same           兩邊狀態與解析後的 body 相同
  fix            兩邊都 200；舊版違反規格、新版符合
  legal          兩邊都 200、答案不同、都符合規格（規格允許多種答案）
  regress-money  新版 200，而且違反了舊版沒違反的條款（包括舊版本來就錯、新版錯得不一樣）
  both-bad       兩邊都 200、答案不同，新版的違規舊版都有（沒變好也沒變壞）
  known          同 both-bad，但新版的違規全在 --known 名單裡（人確認過的既有 bug）
  b9-reject      舊版 200、新版失敗，且某個權重字串超出宣告的文法（數字、空白、+ - * / ( ) .）
  regress-avail  舊版 200、新版失敗，權重都在文法內
  other          其餘（例如舊版失敗、新版成功且符合規格）
"""

import collections
import json
import re
import sys
from decimal import Decimal, InvalidOperation

EXP = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}
GRAMMAR = re.compile(r"^[0-9+\-*/(). ]+$")
EXPECTED_DEFAULT = {"fix", "b9-reject", "legal"}


def money_minor(text: str, cur: str) -> int:
    num, c = text.split(" ")
    assert c == cur, (text, cur)
    return int(Decimal(num) * 10 ** EXP[cur])


def violations(req: dict, body: dict) -> set[str]:
    """一個 200 回應違反了哪些規格條款（空集合 = 符合）。"""
    cur = req["currency"]
    try:
        d = Decimal(req["amount"])
    except InvalidOperation:
        return {"amount-not-number"}
    if not d.is_finite():
        return {"B8"}
    out = set()
    scaled = d * 10 ** EXP[cur]
    if scaled != scaled.to_integral_value():
        out.add("B2")                                   # 規格：小數位數超過幣別允許的，必須拒絕
    names = list(req["weights"])
    if sorted(body) != sorted(names):
        return out | {"participants"}
    shares = {n: money_minor(body[n], cur) for n in names}
    if sum(shares.values()) != int(scaled):             # B2 的輸入：和「伺服器截斷後的金額」比
        out.add("sum")                                  # 規格 1：總和剛好等於原金額
    groups = collections.defaultdict(list)
    for n in names:                                     # 權重字串相同（去空白後）→ 權重一定相同
        groups[req["weights"][n].strip()].append(shares[n])
    if any(max(g) - min(g) > 1 for g in groups.values()):
        out.add("fairness")                             # 規格 2、3：同權重最多差 1 個最小單位
    return out


def classify(rec: dict, known: frozenset = frozenset()) -> str:
    """known：人已經確認過、這次變更不負責的既有違規（例如 B2）。"""
    o, n, req = rec["old"], rec["new"], rec["request"]
    if o["status"] == n["status"] and o["body"] == n["body"]:
        return "same"
    if o["status"] == 200 and n["status"] == 200:
        ov, nv = violations(req, o["body"]), violations(req, n["body"])
        if not nv:
            return "fix" if ov else "legal"
        if not nv <= ov:
            return "regress-money"                      # 新版多出舊版沒有的違規
        return "known" if nv <= known else "both-bad"
    if o["status"] == 200:
        outside = any(not GRAMMAR.match(w) for w in req["weights"].values())
        return "b9-reject" if outside else "regress-avail"
    if n["status"] == 200 and violations(req, n["body"]):
        return "regress-money"
    return "other"


def load(path: str) -> list[dict]:
    return [json.loads(line) for line in open(path)]


def report(path: str, examples: bool = True) -> None:
    recs = [r for r in load(path) if "old" in r and "new" in r]
    by = collections.defaultdict(collections.Counter)
    ex: dict[str, dict] = {}
    hidden = 0
    for r in recs:
        c = classify(r)
        by[c][SRC.get(r["id"], "?")] += 1
        if c not in ex or len(json.dumps(r["request"])) < len(json.dumps(ex[c]["request"])):
            ex[c] = r                                   # 每類挑最短的請求當例子
        if c == "regress-money" and r["old"]["status"] == 200 and violations(r["request"], r["old"]["body"]):
            hidden += 1
    srcs = ["normal", "pbt", "probe"]
    print(f"{'類別':<14}{'合計':>6}" + "".join(f"{s:>8}" for s in srcs) + "   預期？")
    for c in ["same", "fix", "legal", "b9-reject", "regress-money", "regress-avail", "both-bad", "other"]:
        if c in by:
            tag = "" if c == "same" else ("預期" if c in EXPECTED_DEFAULT else "非預期")
            print(f"{c:<14}{sum(by[c].values()):>6}" + "".join(f"{by[c][s]:>8}" for s in srcs) + f"   {tag}")
    if hidden:
        print(f"regress-money 裡，舊版本來就違反規格（新版錯得不一樣）的：{hidden}")
    blind = collections.Counter()
    for r in recs:
        if classify(r) == "same" and r["old"]["status"] == 200:
            blind.update(violations(r["request"], r["old"]["body"]))
    print("一致、但兩邊都違反規格（shadow 看不見）：", dict(sorted(blind.items())) or "0")
    if examples:
        for c, r in ex.items():
            if c == "same":
                continue
            show = lambda s: s["body"] if s["status"] == 200 else s["status"]  # noqa: E731
            print(f"  例 {c}: {json.dumps(r['request'], ensure_ascii=False)}")
            print(f"       old={show(r['old'])}  new={show(r['new'])}")


SRC: dict[str, str] = {}


def load_sources(corpus: str) -> None:
    for r in map(json.loads, open(corpus)):
        SRC[str(r["id"])] = r["src"]


if __name__ == "__main__":
    load_sources(sys.argv[2])
    report(sys.argv[1])
