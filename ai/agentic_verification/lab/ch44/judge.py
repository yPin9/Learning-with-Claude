"""Ch 44：canary / shadow 判定器 → promote / hold / rollback。

這是本章自訂的政策，不是 Kayenta 的演算法（Kayenta 用 Mann-Whitney U 與 98% 信賴區間，見正文）。
每個指標各自給 pass / hold / rollback；任何一個 rollback → rollback，否則任何一個 hold → hold，否則 promote。

  樣本量     任一臂 < MIN_N 筆                                    → hold（還不能下結論）
  錯誤率     drop / timeout / 5xx。兩臂各算 Wilson 95% 區間（lab/ch40/passk.py）
             候選臂下界 > 基準臂上界 → rollback；候選點估計 > 基準上界 → hold
  延遲       兩臂中位數的比值；差距 < LAT_FLOOR_MS 一律 pass（本機迴路的抖動）
             比值 > LAT_ROLLBACK → rollback；> LAT_HOLD → hold
  差異       只有 shadow（mirror=true）才有：classify.py 的分類
             regress-money、regress-avail ≥ 1 → rollback（金額路徑零容忍）
             不在 --allow 名單的其他差異 ≥ 1 → hold（交給人看）
             新版的違規全在 --known 名單（人確認過的既有 bug）→ 不擋
用法：python judge.py run.jsonl [--allow fix,b9-reject,legal] [--known B2] [--truth]
"""

import argparse
import pathlib
import statistics
import sys

import classify

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "ch40"))
from passk import wilson  # noqa: E402

MIN_N = 30
LAT_FLOOR_MS = 2.0
LAT_HOLD, LAT_ROLLBACK = 1.5, 3.0
ORDER = {"pass": 0, "hold": 1, "rollback": 2}


def is_error(side: dict) -> bool:
    s = side["status"]
    return s in ("drop", "timeout") or (isinstance(s, int) and s >= 500)


def arms(recs: list[dict]) -> tuple[list[dict], list[dict], bool]:
    """回傳 (基準臂, 候選臂, 是否為 shadow)。shadow：每筆兩邊都有；canary：依 served 分臂。"""
    if recs and all("old" in r and "new" in r for r in recs):
        return [r["old"] for r in recs], [r["new"] for r in recs], True
    return ([r["old"] for r in recs if r["served"] == "old"],
            [r["new"] for r in recs if r["served"] == "new"], False)


def judge(recs: list[dict], allow: set[str], known: frozenset = frozenset()) -> str:
    base, cand, shadow = arms(recs)
    verdicts = []

    def emit(metric: str, v: str, detail: str) -> None:
        verdicts.append(v)
        print(f"  {metric:<8} {v:<9} {detail}")

    print(f"模式：{'shadow（成對比較，每筆兩邊都跑）' if shadow else 'canary（分臂，各自只看到自己的請求）'}"
          f"；基準 {len(base)} 筆、候選 {len(cand)} 筆")
    if min(len(base), len(cand)) < MIN_N:
        emit("樣本量", "hold", f"任一臂 < {MIN_N} 筆，不下結論")
    else:
        emit("樣本量", "pass", f">= {MIN_N}")
    if base and cand:
        eb, ec = sum(map(is_error, base)), sum(map(is_error, cand))
        bl, bh = wilson(eb, len(base))
        cl, ch = wilson(ec, len(cand))
        v = "rollback" if cl > bh else "hold" if ec / len(cand) > bh else "pass"
        emit("錯誤率", v, f"基準 {eb}/{len(base)} [{bl:.3f},{bh:.3f}]  候選 {ec}/{len(cand)} [{cl:.3f},{ch:.3f}]")
        mb = statistics.median(s["ms"] for s in base)
        mc = statistics.median(s["ms"] for s in cand)
        ratio = mc / mb
        v = ("pass" if mc - mb < LAT_FLOOR_MS else
             "rollback" if ratio > LAT_ROLLBACK else "hold" if ratio > LAT_HOLD else "pass")
        emit("延遲", v, f"中位數 基準 {mb:.2f} ms  候選 {mc:.2f} ms  比值 {ratio:.2f}")
    if shadow:
        cats = [classify.classify(r, known) for r in recs]
        bad = sum(c in ("regress-money", "regress-avail") for c in cats)
        odd = sum(c not in allow and c not in ("same", "known", "regress-money", "regress-avail") for c in cats)
        diff = sum(c != "same" for c in cats)
        v = "rollback" if bad else "hold" if odd else "pass"
        kn = f"；已知 {cats.count('known')}" if known else ""
        emit("差異", v, f"不一致 {diff}/{len(cats)}；回歸 {bad}；名單外待人看 {odd}{kn}")
    else:
        emit("差異", "n/a", "canary 沒有成對回應，看不到「答案對不對」")
    final = max((v for v in verdicts if v in ORDER), key=ORDER.get)
    decision = {"pass": "PROMOTE", "hold": "HOLD", "rollback": "ROLLBACK"}[final]
    print(f"判定：{decision}")
    return decision


def truth(recs: list[dict]) -> None:
    """事後分析（判定器不知道這些）：使用者實際拿到的回應裡，違反規格的有幾筆。"""
    for arm in ("old", "new"):
        served = [r for r in recs if r["served"] == arm and arm in r]
        bad = [r for r in served if r[arm]["status"] == 200 and classify.violations(r["request"], r[arm]["body"])]
        print(f"  事後：由 {arm} 服務 {len(served)} 筆，其中違反規格的 200 回應 {len(bad)} 筆")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--allow", default="fix,b9-reject,legal")
    ap.add_argument("--known", default="", help="人確認過的既有違規，例如 B2")
    ap.add_argument("--truth", action="store_true")
    a = ap.parse_args()
    recs = classify.load(a.log)
    judge(recs, set(a.allow.split(",")), frozenset(filter(None, a.known.split(","))))
    if a.truth:
        truth(recs)


if __name__ == "__main__":
    main()
