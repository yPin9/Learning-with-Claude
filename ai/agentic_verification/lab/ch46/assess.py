"""Ch 46 驗證成熟度自評：讀 repo 的設定檔 + 驗證報告 JSON，給出所在階梯與下一步。

用法：python assess.py <repo> <report.json> [--ladder ladder.toml] [--label 名稱] [--full]
  repo         要評估的專案根目錄（只讀，不改任何檔案）
  report.json  collect.py 產生的報告；L3、L4 的欄位要由外部紀錄（基準、eval、合併歷史）補進去
結束碼：0 = 至少到 L1；1 = 還在 L0；2 = 用法或檔案錯誤。
只用標準函式庫（tomllib 從 3.11 起內建）。
"""

import json
import math
import pathlib
import re
import sys
import tomllib

Z95 = 1.959963984540054  # 雙尾 95% 的常態分位數；wilson() 與 Ch 40 passk.py 相同


def wilson(c: int, n: int) -> tuple[float, float]:
    p, z2 = c / n, Z95 * Z95
    center = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = Z95 * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return max(0.0, center - half), min(1.0, center + half)


def dig(report: dict, path: str):
    cur = report
    for key in path.split("."):
        if not isinstance(cur, dict) or key not in cur:
            return None
        cur = cur[key]
    return cur


def op_rate(kind: str):
    """三種比例條件都要分子分母，缺一個就算沒有證據。回傳 (是否成立, 說明)。"""
    def check(v, limit):
        if kind == "miss_upper_le":
            n, bad = v.get("bug_diffs"), v.get("bug_diffs", 0) - v.get("caught", 0)
            label = "漏抓率"
        elif kind == "fail_upper_le":
            n, bad, label = v.get("merged"), v.get("failed"), "變更失敗率"
        else:
            n, bad, label = v.get("trials"), v.get("trials", 0) - v.get("passed", 0), "通過率"
        if not n or bad is None:
            return False, "缺樣本數"
        lo, hi = wilson(bad, n) if kind != "pass_lower_ge" else wilson(n - bad, n)
        if kind == "pass_lower_ge":
            return lo >= limit, f"{label} {n - bad}/{n}，Wilson 下界 {lo:.3f}（門檻 ≥ {limit}）"
        return hi <= limit, f"{label} {bad}/{n}，Wilson 上界 {hi:.3f}（門檻 ≤ {limit}）"
    return check


OPS = {
    "eq": lambda v, x: (v == x, f"= {v!r}"),
    "exists": lambda v, _: (True, f"= {v!r}"),
    "ge": lambda v, x: (isinstance(v, (int, float)) and v >= x, f"= {v!r}（門檻 ≥ {x}）"),
    "all_pass": lambda v, _: (v["passed"] == v["total"], f"{v['passed']}/{v['total']} 通過"),
    "miss_upper_le": op_rate("miss_upper_le"),
    "fail_upper_le": op_rate("fail_upper_le"),
    "pass_lower_ge": op_rate("pass_lower_ge"),
}


def check(cond: dict, repo: pathlib.Path, report: dict) -> tuple[bool, str]:
    if cond["kind"] == "file":
        hits = sorted({p for g in cond["globs"] for p in repo.glob(g) if p.is_file()})
        if not hits:
            return False, "找不到 " + " / ".join(cond["globs"])
        if "contains" not in cond:
            return True, str(hits[0].relative_to(repo))
        rx = re.compile(cond["contains"])
        good = [p for p in hits if rx.search(p.read_text(errors="replace"))]
        if not good:
            return False, f"{hits[0].relative_to(repo)} 存在，但內容不符"
        return True, str(good[0].relative_to(repo))
    value = dig(report, cond["path"])
    if value is None:
        return False, f"報告沒有 {cond['path']}（沒跑，或沒有紀錄）"
    ok, note = OPS[cond["op"]](value, cond.get("value"))
    return bool(ok), note


def assess(repo: pathlib.Path, report: dict, ladder: dict) -> tuple[str, list]:
    reached, results, broken = "L0", [], False
    for level in ladder["level"]:
        rows = [(c, *check(c, repo, report)) for c in level["cond"]]
        results.append((level, rows))
        if not broken and all(ok for _, ok, _ in rows):
            reached = level["id"]
        else:
            broken = True              # 不能跳階：L1 沒過，L2 全過也不算
    return reached, results


def results_by_id(results: list) -> list:
    return [(lv["id"], rows) for lv, rows in results]


def main(argv: list[str]) -> int:
    args, opts = [a for a in argv if not a.startswith("--")], {}   # --full 是旗標，不帶值
    for flag in ("--ladder", "--label"):
        if flag in argv:
            i = argv.index(flag)
            opts[flag] = argv[i + 1]
            args.remove(argv[i + 1])
    if len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    repo, report_path = pathlib.Path(args[0]), pathlib.Path(args[1])
    ladder_path = pathlib.Path(opts.get("--ladder", pathlib.Path(__file__).with_name("ladder.toml")))
    ladder = tomllib.loads(ladder_path.read_text())
    report = json.loads(report_path.read_text())
    reached, results = assess(repo, report, ladder)
    names = {lv["id"]: lv["name"] for lv in ladder["level"]}
    print(f"== {opts.get('--label', repo.name)}：所在階梯 {reached}"
          + (f" {names[reached]}" if reached != "L0" else " ad hoc"))
    first = next((lv["id"] for lv, rows in results if not all(ok for _, ok, _ in rows)), None)
    for level, rows in results:
        done = sum(ok for _, ok, _ in rows)
        miss = [(c, note) for c, ok, note in rows if not ok]
        if level["id"] == first or "--full" in argv:     # 只展開最低一個未完成的階梯（--full 全部展開）
            print(f"  {level['id']} {level['name']}  {done}/{len(rows)}")
            for cond, note in miss:
                print(f"     未達 {cond['id']:<11} {note}")
        else:
            tail = "  未達：" + " ".join(c["id"].split(".")[1] for c, _ in miss) if miss else ""
            print(f"  {level['id']} {level['name']}  {done}/{len(rows)}{tail}")
    if first:
        print("  下一步：")
        for cond, ok, _ in dict(results_by_id(results))[first]:
            if not ok:
                print(f"     - {cond['fix']}")
    cov = dig(report, "coverage.line_pct")
    if cov is not None:
        print(f"  （參考，不計分）行覆蓋率 {cov}%")
    return 0 if reached != "L0" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
