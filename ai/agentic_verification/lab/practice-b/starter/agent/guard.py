"""練習 B 起始檔：PreToolUse hook。目前原封不動沿用 Ch 12 的 guard_git.py（install_trusted.sh 會一起複製）。

TODO：Ch 12 實測 `git commit --no-verif` 穿得過；agent 也還能直接改護欄設定檔。補上你認為該擋的寫法，
並想清楚哪些擋不住、要交給誰。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guard_git  # noqa: E402

if __name__ == "__main__":
    sys.exit(guard_git.main())
