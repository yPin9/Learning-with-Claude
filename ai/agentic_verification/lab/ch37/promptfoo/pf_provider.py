"""promptfoo 的自訂 Python provider：底層呼叫 claude -p（或重播凍結回覆）。

promptfoo 內建的 anthropic:messages:<模型> provider 需要 ANTHROPIC_API_KEY；這台機器沒有，所以自己包一層。
環境變數：CH37_REPLAY=<資料夾> 重播、CH37_FREEZE=<資料夾> 凍結 live 呼叫（和 Inspect 那邊同一套 complete()）。
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness_common import complete  # noqa: E402


def call_api(prompt: str, options: dict, context: dict) -> dict:
    model = options.get("config", {}).get("model", "claude-haiku-5-5")
    try:
        r = complete(prompt, model, task=context["vars"]["task"], framework="promptfoo",
                     replay=os.environ.get("CH37_REPLAY") or None, freeze=os.environ.get("CH37_FREEZE") or None,
                     index=context.get("repeatIndex"))
    except Exception as e:            # 回傳 error，promptfoo 會把這一列記成 ERROR 而不是 FAIL
        return {"error": str(e)}
    return {
        "output": r["text"],
        "cost": r["cost_usd"],
        "tokenUsage": {"prompt": r["input_tokens"], "completion": r["output_tokens"],
                       "total": r["input_tokens"] + r["output_tokens"], "numRequests": 1},
        "metadata": {"model_actual": r["model_actual"], "source": r["source"]},
    }
