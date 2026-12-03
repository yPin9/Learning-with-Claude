#!/usr/bin/env python3
"""上線後抽樣複評要抽多少（Ch 33 觀測計畫）：Wilson 區間寬度、每週警報的誤報率與偵測率、評審成本。

只讀凍結檔與 data/events.db，不呼叫模型：
  - 基準通過率取 Ch 32 的 v2（runs/judge_on_testset_v2 經 calibrate.py --target 的 observed pass）；
  - 每次評審呼叫的等值成本取 runs/judge_on_testset_v2/results.jsonl 的 cost_usd 平均（以 2026-11 官方價目為準）；
  - 每週回應量取 data/events.db 模擬試點（2027-01，合成資料）treatment 組的 nl_response_shown。

  uv run python scripts/monitor_sample_size.py

警報規則（artifacts/monitoring-plan.md）：每週隨機抽 n 筆，評審判的 CR-J3 通過率低於 launch-gates.md 的「上線」門檻
（不通過筆數 > floor((1 − 0.85) × n)）就讀原始輸出。這裡算兩個機率（二項分布，假設每筆獨立）：
  誤報率：真實通過率維持 Ch 32 的水準時，一週就觸發的機率；
  偵測率：真實通過率掉到「試點」門檻 0.70 時，一週就觸發的機率。
"""
import json
import math
import pathlib
import sqlite3
import subprocess
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "scripts"))
from ci import wilson  # noqa: E402


def binom_cdf(k: int, n: int, p: float) -> float:
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, k + 1))


def main() -> int:
    cal = json.loads(subprocess.run(
        ["uv", "run", "python", "scripts/calibrate.py", "--labels", "labels/calib_pool_author_judged.jsonl",
         "--judge", "runs/judge_v2_on_calib", "--split", "labels/split.json", "--target", "runs/judge_on_testset_v2", "--json"],
        cwd=LAB, capture_output=True, text=True, check=True).stdout)
    rows = [json.loads(l) for l in (LAB / "runs/judge_on_testset_v2/results.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    judge_cost = sum(r["cost_usd"] for r in rows) / len(rows)
    con = sqlite3.connect(LAB / "data/events.db")
    weekly = con.execute(
        "SELECT CAST((julianday(date(ts)) - julianday('2027-01-04')) / 7 AS INTEGER) + 1 AS wk, "
        "COUNT(*), SUM(json_extract(props, '$.action') IN ('clarify', 'decline')) "
        "FROM pilot_events WHERE name = 'nl_response_shown' GROUP BY wk ORDER BY wk").fetchall()

    print("模擬試點（合成資料）每週回應數與其中追問＋婉拒的筆數：")
    for wk, n, cd in weekly:
        print(f"  第 {wk} 週：{n} 筆回應，clarify＋decline {cd} 筆")
    print(f"評審每次呼叫的等值成本（runs/judge_on_testset_v2 的平均，{len(rows)} 筆）：${judge_cost:.4f}")

    gates = {"CR-J1": (0.80, 0.65), "CR-J3": (0.85, 0.70)}
    for c, (go, pilot) in gates.items():
        p = cal[c]["estimate"]["p_obs"]
        print(f"\n{c}：Ch 32 v2 評審判的通過率 {p:.4f}（{cal[c]['estimate']['n_target']} 筆適用）；上線門檻 {go}、試點門檻 {pilot}")
        print(f"  {'n':>4}  {'若觀測＝基準的 Wilson 95%':>26}  {'觸發條件':>10}  {'誤報率':>7}  {'偵測率(真值=' + str(pilot) + ')':>16}")
        for n in (20, 30, 50, 100, 200):
            k = round(p * n)
            lo, hi = wilson(k, n, 1.96)
            max_fail_ok = math.floor(round((1 - go) * n, 9))
            # 觸發＝不通過筆數 > max_fail_ok ⇔ 通過筆數 < n − max_fail_ok
            false_alarm = binom_cdf(n - max_fail_ok - 1, n, p)
            detect = binom_cdf(n - max_fail_ok - 1, n, pilot)
            print(f"  {n:>4}  {k:>3}/{n:<3} → [{lo:.3f}, {hi:.3f}]  {'不通過>' + str(max_fail_ok):>10}  {false_alarm:>7.3f}  {detect:>16.3f}")
    for n in (50, 30):
        print(f"\n每週評審 {n} 筆的等值成本：${n * judge_cost:.2f}；四週 ${4 * n * judge_cost:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
