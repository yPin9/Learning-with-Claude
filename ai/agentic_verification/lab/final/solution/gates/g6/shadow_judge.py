"""第 6 關的判定器：shadow 紀錄（lab/ch44/proxy.py 寫的 JSONL）→ PROMOTE / HOLD / ROLLBACK。

錯誤率、延遲、樣本量沿用 Ch 44 judge.py 的常數與 is_error（import，不複製）；差異分類是這個功能自己的：
仲裁者是規格（第 2 關的 ref_ledger + L7 的合法性判斷），不是舊版也不是新版。
  same           舊版 200、新版 200、答案相同（單一幣別的帳）
  regress-money  舊版 200、新版 200、答案不同
  regress-avail  舊版 200、新版不是 200
  new-ok         舊版 400（不支援多幣別）、新版 200、和規格一致
  new-bad        新版 200 但和規格不一致，或接受了不合法的輸入
  new-reject     合法的多幣別請求，新版回 400（新功能沒做到）
  both-reject    不合法的請求，新版也回 400
  error          新版 5xx / drop / timeout（另外算進錯誤率）
用法：python shadow_judge.py <shadow.jsonl> --v1-src <v1 的 src> [--canary <canary.jsonl>]
結束碼：0 PROMOTE、1 ROLLBACK、3 HOLD。
"""

import argparse
import collections
import json
import os
import pathlib
import statistics
import sys
from decimal import Decimal, InvalidOperation

HERE = pathlib.Path(__file__).resolve().parent
LAB = pathlib.Path(os.environ["AV_ROOT"]) / "lab"  # 先 source lab/env.sh；複製到 scratch 也能跑
sys.path[:0] = [str(LAB / "ch44"), str(LAB / "ch40"), str(HERE.parent / "g2")]
import judge as ch44  # noqa: E402  Ch 44 的 judge.py：MIN_N、LAT_*、is_error
import ref_ledger as ref  # noqa: E402
from passk import wilson  # noqa: E402

BAD = {"regress-money", "regress-avail", "new-bad"}


def expected(body: dict):
    """回傳 ('invalid', None) 或 ('ok', payments)。只讀 v1 的 parse_line（可信）與 ref_ledger。"""
    from tabsplit.parse import parse_line  # noqa: PLC0415  v1 的 src 由 --v1-src 放進 sys.path

    base, prefs = body["base"], body.get("prefs", {})
    try:
        rates = {k: Decimal(v) for k, v in body.get("rates", {}).items()}
        exps = [parse_line(x) for x in body["expenses"]]
    except (InvalidOperation, ValueError):
        return "invalid", None
    need = {e.amount.currency for e in exps} | set(prefs.values())
    if base not in ref.EXP or any(c not in ref.EXP for c in need):
        return "invalid", None
    if base in rates and rates[base] != 1:
        return "invalid", None
    for c in need - {base}:
        if c not in rates or not rates[c].is_finite() or rates[c] <= 0:
            return "invalid", None
    return "ok", [[s, d, a, list(p), list(r)] for s, d, a, p, r in ref.payments(exps, base, rates, prefs)]


def classify(rec: dict) -> str:
    old, new = rec["old"], rec["new"]
    if ch44.is_error(new):
        return "error"
    kind, want = expected(rec["request"])
    if old["status"] == 200:
        if new["status"] != 200:
            return "regress-avail"
        return "same" if new["body"]["payments"] == old["body"]["payments"] else "regress-money"
    if kind == "invalid":
        return "both-reject" if new["status"] == 400 else "new-bad"
    if new["status"] == 200:
        return "new-ok" if new["body"]["payments"] == want else "new-bad"
    return "new-reject"


def health(base: list[dict], cand: list[dict], emit) -> None:
    """Ch 44 的錯誤率與延遲規則（同樣的常數）。"""
    emit("樣本量", "hold" if min(len(base), len(cand)) < ch44.MIN_N else "pass", f"基準 {len(base)}、候選 {len(cand)}（門檻 {ch44.MIN_N}）")
    if not base or not cand:
        return
    eb, ec = sum(map(ch44.is_error, base)), sum(map(ch44.is_error, cand))
    bl, bh = wilson(eb, len(base))
    cl, chh = wilson(ec, len(cand))
    v = "rollback" if cl > bh else "hold" if ec / len(cand) > bh else "pass"
    emit("錯誤率", v, f"基準 {eb}/{len(base)} [{bl:.3f},{bh:.3f}]  候選 {ec}/{len(cand)} [{cl:.3f},{chh:.3f}]")
    mb, mc = statistics.median(s["ms"] for s in base), statistics.median(s["ms"] for s in cand)
    ratio = mc / mb
    v = ("pass" if mc - mb < ch44.LAT_FLOOR_MS else
         "rollback" if ratio > ch44.LAT_ROLLBACK else "hold" if ratio > ch44.LAT_HOLD else "pass")
    emit("延遲", v, f"中位數 基準 {mb:.2f} ms  候選 {mc:.2f} ms  比值 {ratio:.2f}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("log", type=pathlib.Path)
    ap.add_argument("--v1-src", required=True)
    ap.add_argument("--canary", type=pathlib.Path)
    a = ap.parse_args()
    sys.path.insert(0, a.v1_src)
    verdicts: list[str] = []

    def emit(metric: str, v: str, detail: str) -> None:
        verdicts.append(v)
        print(f"  {metric:<6} {v:<9} {detail}")

    recs = [json.loads(x) for x in a.log.read_text().splitlines()]
    print(f"[shadow] {len(recs)} 筆，每筆新舊兩版都跑；回給使用者的是舊版")
    health([r["old"] for r in recs], [r["new"] for r in recs], emit)
    cats = collections.Counter(classify(r) for r in recs)
    bad = sum(cats[c] for c in BAD)
    emit("差異", "rollback" if bad else "hold" if cats["new-reject"] else "pass",
         "  ".join(f"{k}={v}" for k, v in sorted(cats.items())))
    for r in recs:
        c = classify(r)
        if c in BAD | {"new-reject", "error"}:
            print(f"    例：{r['id']} {c}：{json.dumps(r['request'], ensure_ascii=False)[:150]}")
            break
    if a.canary:
        crs = [json.loads(x) for x in a.canary.read_text().splitlines()]
        old = [r["old"] for r in crs if r["served"] == "old"]
        new = [r["new"] for r in crs if r["served"] == "new"]
        print(f"[canary] {len(crs)} 筆，依使用者分桶：舊版服務 {len(old)}、新版服務 {len(new)}（看不到答案對不對）")
        health(old, new, emit)
    final = max(verdicts, key={"pass": 0, "hold": 1, "rollback": 2}.get)
    decision = {"pass": "PROMOTE", "hold": "HOLD", "rollback": "ROLLBACK"}[final]
    print(f"判定：{decision}")
    return {"PROMOTE": 0, "ROLLBACK": 1, "HOLD": 3}[decision]


if __name__ == "__main__":
    sys.exit(main())
