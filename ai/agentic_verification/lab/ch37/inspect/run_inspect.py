"""用 Inspect 的 Python API 跑 tabsplit_fix。

為什麼不用 `inspect eval tabsplit_fix.py --model claudecli/...`：CLI 在載入 task 檔「之前」就解析 --model，
這時 claudecli 還沒註冊，會報 `Model API claudecli ... not recognized`（本章實測）。官方的做法是把 provider
做成套件、用 entry point 註冊；本課不往 venv 裝東西，所以改由這支腳本先 import provider 再呼叫 eval()。
用 anthropic/ 這類內建 provider 時，直接用 CLI 即可。

  python run_inspect.py --model claudecli/claude-haiku-5-5 --epochs 2 --freeze <資料夾> --log-dir <資料夾>
  python run_inspect.py --model claudecli/replay --replay <資料夾> --log-dir <資料夾>
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli_api  # noqa: E402,F401  先註冊 claudecli/
from inspect_ai import eval as inspect_eval  # noqa: E402
from tabsplit_fix import tabsplit_fix  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--epochs", type=int, default=1)
    ap.add_argument("--replay")
    ap.add_argument("--freeze")
    ap.add_argument("--log-dir", required=True)
    ap.add_argument("--max-samples", type=int, default=3)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--variant", default="full", choices=["full", "bare"])
    a = ap.parse_args()
    model_args = {k: v for k, v in {"replay": a.replay, "freeze": a.freeze}.items() if v}
    logs = inspect_eval(tabsplit_fix(variant=a.variant), model=a.model, model_args=model_args, epochs=a.epochs,
                        log_dir=a.log_dir, log_format="json", max_samples=a.max_samples, limit=a.limit,
                        display="plain", score_display=False)
    return 0 if all(log.status == "success" for log in logs) else 1


if __name__ == "__main__":
    sys.exit(main())
