"""練習 E 起始檔：用 codex exec 當第二個 reviewer，輸出格式要和 Ch 34 的 run_reviewer.py 一樣，score.py 才讀得懂。

用法（先 source env.sh；scratch 一定要在 repo 外）：
  python run_codex.py <基準資料夾> <scratch 根目錄> <凍結輸出資料夾> d01 d02 ... [--k 2]
每個 run 要產生：
  <輸出>/<dNN>-k<k>/events.jsonl   codex exec --json 的原始 JSONL（score.py 從這裡稽核工具呼叫）
  <輸出>/<dNN>-k<k>/review.json    最後回覆解析成的 {verdict, comments}；解析不出來就寫 null
  <輸出>/usage.tsv                 一列一個 run：run、start_utc、prompt_sha、rubric_sha、model_flag、token 數……
                                   （不要叫 meta.tsv：score.py 會把 meta.tsv 的 cost_usd 當美元加總）
scratch 結構必須是 <scratch 根目錄>/<dNN>-k<k>/，score.py --scratch-root 靠它判斷「自己的 scratch」。
"""

import argparse
import os
import pathlib
import subprocess
import sys

LAB = pathlib.Path(os.environ["AV_TC"]).parent / "lab"
BENCH_TOOLS = LAB / "ch34" / "bench"
sys.dont_write_bytecode = True
sys.path.insert(0, str(BENCH_TOOLS))
from run_reviewer import build_prompt, sha  # noqa: E402,F401


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("bench"); ap.add_argument("scratch"); ap.add_argument("out"); ap.add_argument("ids", nargs="+")
    ap.add_argument("--k", type=int, default=1)
    a = ap.parse_args()
    bench, scratch, out = pathlib.Path(a.bench).resolve(), pathlib.Path(a.scratch).resolve(), pathlib.Path(a.out)
    for k in range(1, a.k + 1):
        for did in a.ids:
            repo = scratch / f"{did}-k{k}"
            subprocess.run(["bash", str(BENCH_TOOLS / "mkrepo.sh"), str(bench), did, str(repo)], check=True)
            prompt = build_prompt(bench, did)
            # TODO 1：組 codex exec 指令。想清楚：要不要載入使用者的 ~/.codex/config.toml？沙箱用哪一種？
            #         最後回覆怎麼強制成 schema.json 的格式？-o 寫到哪裡（不要寫進受審的 repo）？
            # TODO 2：環境變數。source env.sh 之後 PATH 含課程的 .toolchain 路徑——對受測 agent 是線索外洩
            # TODO 3：跑起來（prompt 從 stdin 給），設逾時；這台 Mac 沒有 timeout 指令，用 subprocess 的 timeout
            # TODO 4：存 events.jsonl、review.json，在 usage.tsv 加一列（turn.completed 事件裡有 usage）
            raise NotImplementedError(f"run_codex.py：{repo} 建好了，但還沒寫呼叫 codex 的部分")


if __name__ == "__main__":
    main()
