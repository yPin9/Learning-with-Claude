"""Inspect AI 的自訂 model provider：model 名稱 claudecli/<模型>，底層呼叫 claude -p。

為什麼要這個：Inspect 內建的 anthropic/ provider 走 Anthropic API，需要 ANTHROPIC_API_KEY；
這台機器只有 Claude Code 的登入，沒有 API 金鑰。有金鑰的讀者把 --model 換成 anthropic/claude-haiku-5-5 即可，
task 檔一行都不用改——這正是把「模型」和「solver / scorer」分開的好處。

model_args（CLI 用 -M 傳）：
  replay=<資料夾>  不呼叫模型，重播凍結的回覆（run.sh 用）
  freeze=<資料夾>  把 live 呼叫的原始 JSON 存下來（paid.sh 用）
"""

import asyncio
import sys
from pathlib import Path
from typing import Any

from inspect_ai.model import ChatMessage, GenerateConfig, ModelAPI, ModelOutput, ModelUsage, modelapi
from inspect_ai.tool import ToolChoice, ToolInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness_common import complete  # noqa: E402


class ClaudeCLIAPI(ModelAPI):
    def __init__(self, model_name: str, base_url: str | None = None, api_key: str | None = None,
                 api_key_vars: list[str] = [], config: GenerateConfig = GenerateConfig(), **model_args: Any) -> None:
        super().__init__(model_name, base_url, api_key, api_key_vars, config)
        self.replay = model_args.get("replay")
        self.freeze = model_args.get("freeze")

    async def generate(self, input: list[ChatMessage], tools: list[ToolInfo], tool_choice: ToolChoice,
                       config: GenerateConfig) -> ModelOutput:
        if tools:
            raise RuntimeError("claudecli provider 不支援工具呼叫：它只把對話文字交給 claude -p --tools ''")
        prompt = "\n\n".join(m.text for m in input if m.role == "user")
        task = (input[0].metadata or {}).get("task", "?") if input else "?"
        r = await asyncio.to_thread(complete, prompt, self.model_name, task=task, framework="inspect",
                                    replay=self.replay, freeze=self.freeze)
        out = ModelOutput.from_content(model=r["model_actual"] or self.model_name, content=r["text"],
                                       error="claude -p 回報 is_error" if r["is_error"] else None)
        out.usage = ModelUsage(input_tokens=r["input_tokens"], output_tokens=r["output_tokens"],
                               total_tokens=r["input_tokens"] + r["output_tokens"], total_cost=r["cost_usd"])
        out.metadata = {"source": r["source"], "model_actual": r["model_actual"]}
        return out


@modelapi(name="claudecli")
def claudecli() -> type[ModelAPI]:
    return ClaudeCLIAPI
