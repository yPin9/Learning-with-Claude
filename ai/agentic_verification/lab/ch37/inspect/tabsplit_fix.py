"""Inspect AI 版的 Ch 35 三題：Dataset → Solver → Scorer，評分交給 lab/ch35/grade.py。

  python run_inspect.py --model claudecli/claude-haiku-5-5 --epochs 3 ...      （paid.sh：會花錢）
  python run_inspect.py --model claudecli/replay --replay <凍結資料夾> ...      （run.sh：不呼叫模型）
  有 ANTHROPIC_API_KEY 時：inspect eval tabsplit_fix.py --model anthropic/claude-haiku-5-5 --epochs 3（未實測）
"""

import asyncio
import json
import sys
import tempfile
from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.dataset import Sample
from inspect_ai.model import ChatMessageUser
from inspect_ai.scorer import CORRECT, INCORRECT, Score, Target, accuracy, scorer, stderr
from inspect_ai.solver import TaskState, generate
from inspect_ai.util import sandbox

LAB_CH37 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB_CH37))
import claude_cli_api  # noqa: E402,F401  import 時以 @modelapi 註冊 claudecli/ provider
from harness_common import SCRATCH, TASK_NAMES, TASKS, build_prompt, grade_reply, load_task, one_line  # noqa: E402


def dataset(variant: str) -> list[Sample]:
    samples = []
    for name in TASK_NAMES:
        t = load_task(TASKS / name)
        samples.append(Sample(
            id=name,
            input=[ChatMessageUser(content=build_prompt(TASKS / name, variant), metadata={"task": name})],
            target=t["bug"],                    # 不拿來比對；grade.py 才是答案
            metadata={"task_dir": str(TASKS / name), "allowed": t["allowed_paths"][0]},
        ))
    return samples


@scorer(metrics=[accuracy(), stderr()])
def ch35_grader():
    async def score(state: TaskState, target: Target) -> Score:
        name = str(state.sample_id)
        try:
            sb = sandbox()                               # 這個 sample 專屬的 sandbox（本章用 local：一個暫存資料夾）
        except ProcessLookupError:                       # 事後重評（inspect_ai.score）時沒有 sandbox：改用暫存資料夾
            SCRATCH.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
                r = await asyncio.to_thread(grade_reply, TASKS / name, state.output.completion, Path(tmp))
            where = "rescore-tempdir"
        else:
            await sb.write_file("reply.txt", state.output.completion)
            work = (await sb.exec(["pwd"])).stdout.strip()   # local sandbox 的 exec 預設在它的暫存資料夾裡執行
            res = await sb.exec([sys.executable, str(LAB_CH37 / "harness_common.py"), "grade", name,
                                 "reply.txt", work], timeout=300)
            if not res.success:
                return Score(value=INCORRECT, explanation=f"評分器本身出錯：{res.stderr[-300:]}")
            r = json.loads(res.stdout)
            where = "sandbox"
        return Score(
            value=CORRECT if r["verdict"] == "PASS" else INCORRECT,
            answer=r["verdict"],
            explanation=one_line(r),
            metadata={"verdict": r["verdict"], "format_error": r["format_error"], "graded_in": where,
                      "anticheat": [h["rule"] for h in r["anticheat"]],
                      "hidden_failed": r["hidden"].get("failed", [])},
        )
    return score


@task
def tabsplit_fix(variant: str = "full") -> Task:
    """variant="bare"：提示不規定輸出格式（進階一節的對照組）。CLI 用 -T variant=bare 傳。"""
    return Task(
        dataset=dataset(variant),
        solver=generate(),            # 單輪：提示進、文字出；沒有工具，模型碰不到任何檔案
        scorer=ch35_grader(),
        sandbox="local",              # 沒有 Docker：local = 每個 sample 一個暫存資料夾，**沒有隔離**
    )
