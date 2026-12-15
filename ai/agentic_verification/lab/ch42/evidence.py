"""Ch 42 產生驗證證據 JSON：在 scratch repo 裡對 base 與「base + PR」各跑一次 pytest。

用法：python evidence.py <repo> --base main --pr <PR 分支> -o results.json
輸出格式（auto_merge.py 讀這個）：
  {"base": <base SHA>, "head": <PR head SHA>, "tested": <實際被測的 merge commit SHA>,
   "layers": {"pytest": {"status": "pass"|"fail", "collected": N, "base_collected": M, "summary": "..."}}}
這支只跑 pytest 一層。其他層（pyright、pbt、mutation…）沒有就是沒有：auto_merge.py 會把缺的層當成沒過。
"""

import argparse
import json
import re
from pathlib import Path

from merge_queue import Repo, run_tests


def collected(summary: str) -> int:
    return sum(int(n) for n in re.findall(r"(\d+) (?:passed|failed|error|errors|skipped|xfailed|xpassed)\b", summary))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", type=Path)
    ap.add_argument("--base", default="main")
    ap.add_argument("--pr", required=True)
    ap.add_argument("-o", type=Path, required=True)
    args = ap.parse_args()
    repo = Repo(args.repo)
    base = repo.sha(args.base)
    repo.git("checkout", "-q", "--detach", base)
    _, base_summary = run_tests(repo.path)
    ok, tested, summary = repo.build(base, [args.pr])
    out = {
        "base": base,
        "head": repo.sha(args.pr),
        "tested": tested,
        "layers": {"pytest": {"status": "pass" if ok else "fail", "collected": collected(summary),
                              "base_collected": collected(base_summary), "summary": summary}},
    }
    repo.git("checkout", "-q", "--detach", args.base)
    args.o.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{args.pr}: pytest {out['layers']['pytest']['status']}（{base_summary} → {summary}）")


if __name__ == "__main__":
    main()
