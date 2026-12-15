"""讀一份 Inspect 的 log（JSON 格式），印出每個 sample × epoch 的裁決與總表。

  python report.py <log.json>
用 Inspect 的公開 API read_eval_log 讀，不自己解析 JSON：log 格式改版時由 Inspect 負責相容。
"""

import sys

from inspect_ai.log import read_eval_log


def main() -> None:
    log = read_eval_log(sys.argv[1])
    print(f"task={log.eval.task}  model={log.eval.model}  status={log.status}  epochs={log.eval.config.epochs}")
    def src(s) -> str:   # 回覆來源：live 或 replay 的凍結檔名（取時間戳那段）；依它排序，重播時順序才固定
        m = (s.output.metadata or {}) if s.output else {}
        return m.get("source", "?").split("__")[-1].removesuffix(".json")

    for s in sorted(log.samples or [], key=lambda s: (str(s.id), src(s))):
        sc = next(iter((s.scores or {}).values()), None)
        actual = (s.output.metadata or {}).get("model_actual", "?") if s.output else "?"
        cost = s.output.usage.total_cost if s.output and s.output.usage else None
        cost_s = f"${cost:.4f}" if cost is not None else "—"
        print(f"  {s.id:<16} {src(s):<24} {actual:<17} {cost_s:>8}  {sc.explanation if sc else '（沒有分數）'}")
    for r in log.results.scores if log.results else []:
        print("  " + "  ".join(f"{k}={m.value:.3f}" for k, m in r.metrics.items()))


if __name__ == "__main__":
    main()
