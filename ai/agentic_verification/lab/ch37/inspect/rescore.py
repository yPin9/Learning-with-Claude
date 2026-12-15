"""用 Inspect 的 score() 重評一份凍結的 log：不呼叫模型，拿 log 裡存的模型輸出重新跑 scorer。

  python rescore.py <log.json> <輸出的新 log.json>
評分器（grade.py、隱藏測試）改過之後，用它確認舊的模型輸出在新評分器下的分數。
注意：score() 不會建立 sandbox，所以 ch35_grader 走「沒有 sandbox 就用暫存資料夾」那條路（實測）。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli_api  # noqa: E402,F401
from inspect_ai import score  # noqa: E402
from inspect_ai.log import read_eval_log, write_eval_log  # noqa: E402
from tabsplit_fix import ch35_grader  # noqa: E402

log = read_eval_log(sys.argv[1])
new = score(log, scorers=ch35_grader(), action="overwrite", display="none")
write_eval_log(new, sys.argv[2])
print(f"重評 {len(new.samples or [])} 個 sample → {Path(sys.argv[2]).name}")
