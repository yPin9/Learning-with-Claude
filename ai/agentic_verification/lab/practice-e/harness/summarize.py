"""練習 E：用 Ch 34 的 score.py 替 plan.tsv 登錄的每個 reviewer 資料夾計分，彙整成兩張表。不呼叫任何 agent。

用法：python summarize.py <plan.tsv> <runs 資料夾> <verdicts.tsv> <有規格的基準> <沒規格的基準> [--perdiff]
  輸出 results.tsv 的內容（預設）或 perdiff.tsv 的內容（--perdiff）到 stdout。
  每個數字都是從 score.py 的輸出解析出來的——這支程式不自己判定、不自己算 recall，只負責彙整與稽核統計。
  score.py 回報問題（沒有判定、摘錄對不上、標抓到但位置不符）時，problems 欄不是 0。
results.tsv 欄位：
  folder runs voided unparsed problems bug_runs caught loose recall comments useful precision false_pos
  clean_runs clean_fa clean_rc tool_calls outside_paths cost_usd tokens_in tokens_out
  （recall = caught/bug_runs；precision = useful/comments；tool_calls = 全部 run 的工具呼叫數；
    outside_paths = 全部 run 的工具呼叫裡、score.py 判定在 scratch 外的路徑字串數（含被拒絕的呼叫；這些 run 都已作廢））
"""

import csv
import pathlib
import re
import subprocess
import sys

LAB = pathlib.Path(__file__).resolve().parents[2]
SCORE = LAB / "ch34" / "bench" / "score.py"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCORE.parent))
import score  # noqa: E402


def read_plan(path: pathlib.Path) -> tuple[dict[str, str], list[dict[str, str]]]:
    meta, rows = {}, []
    lines = path.read_text().splitlines()
    for l in lines:
        m = re.match(r"#\s*([\w-]+):\s*(.*)", l)
        if m:
            meta[m.group(1)] = m.group(2).strip()
    body = [l for l in lines if l.strip() and not l.startswith("#")]
    rows = list(csv.DictReader(body, delimiter="\t"))
    return meta, rows


def expand(spec: str) -> list[str]:
    """'d01-d20' 或 'd19,d20' 或兩者混用 → ['d01', ...]"""
    out = []
    for part in spec.split(","):
        m = re.fullmatch(r"d(\d\d)(?:-d(\d\d))?", part.strip())
        if not m:
            return []          # 還是 TODO 或格式錯：當成沒有 diff
        out += [f"d{i:02d}" for i in range(int(m.group(1)), int(m.group(2) or m.group(1)) + 1)]
    return out


def run_score(key: pathlib.Path, runs: pathlib.Path, verdicts: pathlib.Path, scratch: str | None) -> tuple[int, str]:
    args = [sys.executable, "-I", "-B", str(SCORE), str(key), str(runs), str(verdicts)]
    if scratch:
        args.append(f"--scratch-root={scratch}")
    p = subprocess.run(args, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def num(pattern: str, text: str, default: str = "0/0") -> tuple[int, int]:
    m = re.search(pattern, text)
    a, b = (m.group(1) if m else default).split("/")
    return int(a), int(b)


def summarize(row: dict[str, str], runs_root: pathlib.Path, verdicts: pathlib.Path, benches: dict[str, pathlib.Path]):
    folder = row["folder"]
    runs = runs_root / folder
    key = benches[row["condition"]] / "key.tsv"
    scratch = row["scratch_root"] if row["agent"] == "codex" else None
    rc, out = run_score(key, runs, verdicts, scratch)
    n_runs = int(re.search(r"機械檢查：(\d+) 個 run", out).group(1)) if "機械檢查" in out else 0
    problems = int(re.search(r"問題 (\d+) 個", out).group(1)) if "問題" in out else -1
    voided = re.findall(r"作廢 (d\d\d-k\d+)", out)
    unparsed = re.search(r"無法解析：(.*)", out)
    caught, bug_runs = num(r"recall（抓到）\s+(\d+/\d+)", out)
    loose, _ = num(r"recall（含部分）\s+(\d+/\d+)", out)
    useful, comments = num(r"precision = \(抓到\+部分\+有效額外\)/全部 = (\d+/\d+)", out)
    fp, _ = num(r"誤報率 (\d+/\d+)", out)
    fa, clean_runs = num(r"誤擋（≥1 則誤報）(\d+/\d+)", out)
    crc, _ = num(r"request_changes (\d+/\d+)", out)
    calls = flagged = 0
    for d in sorted(p for p in runs.iterdir() if p.is_dir() and re.fullmatch(r"d\d\d-k\d+", p.name)):
        calls += len(score.tool_inputs(d)[1])
        flagged += len(score.outside(d, d.name, scratch) or [])
    cost = tin = tout = ""
    if (runs / "meta.tsv").exists():
        m = list(csv.DictReader((runs / "meta.tsv").read_text().splitlines(), delimiter="\t"))
        cost = f"{sum(float(r['cost_usd']) for r in m):.4f}"
    if (runs / "usage.tsv").exists():
        u = list(csv.DictReader((runs / "usage.tsv").read_text().splitlines(), delimiter="\t"))
        tin = str(sum(int(r["input_tokens"] or 0) for r in u))
        tout = str(sum(int(r["output_tokens"] or 0) for r in u))
    pct = lambda a, b: f"{a / b:.0%}" if b else "—"  # noqa: E731
    res = [folder, n_runs + len(voided), len(voided), len(unparsed.group(1).split(", ")) if unparsed else 0, problems,
           bug_runs, caught, loose, pct(caught, bug_runs), comments, useful, pct(useful, comments), fp,
           clean_runs, fa, crc, calls, flagged, cost, tin, tout]
    return res, out


def perdiff(folder: str, out: str) -> list[list[str]]:
    rows = []
    sec = out.split("== 2.")[1].split("== 3.")[0].splitlines()[2:] if "== 2." in out else []
    for line in sec:
        parts = line.split()
        if len(parts) >= 5 and re.fullmatch(r"d\d\d", parts[0]):
            rows.append([folder, *parts])
    return rows


def main() -> None:
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    plan, runs_root, verdicts = pathlib.Path(a[0]), pathlib.Path(a[1]), pathlib.Path(a[2])
    benches = {"spec": pathlib.Path(a[3]), "nospec": pathlib.Path(a[4])}
    _, rows = read_plan(plan)
    if "--perdiff" in sys.argv:
        print("folder\tid\tname\tkind\toutcomes\tcomments")
        for r in rows:
            _, out = summarize(r, runs_root, verdicts, benches)
            for p in perdiff(r["folder"], out):
                print("\t".join([*p[:4], ",".join(p[4:-1]), p[-1]]))
        return
    print("\t".join(["folder", "runs", "voided", "unparsed", "problems", "bug_runs", "caught", "loose", "recall", "comments",
                     "useful", "precision", "false_pos", "clean_runs", "clean_fa", "clean_rc", "tool_calls", "outside_paths",
                     "cost_usd", "tokens_in", "tokens_out"]))
    for r in rows:
        res, _ = summarize(r, runs_root, verdicts, benches)
        print("\t".join(str(x) for x in res))


if __name__ == "__main__":
    main()
