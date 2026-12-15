"""agent trailer 的格式與隱私檢查。可當 commit-msg hook，也可掃整段歷史。

用法：python trailer_lint.py <commit 訊息檔>        # commit-msg hook：$1 是訊息檔
      python trailer_lint.py --repo <repo> [rev-range] # 掃歷史（預設 HEAD）
規則：
  T1 Agent-* 的 key 只能用允許清單裡的
  T2 有任何 Agent-* 就必須有 Agent-Model
  T3 Agent-Session 必須是不透明的短 run id（run-xxxx），不能是原始 session UUID
  T4 任何 trailer 值都不能含家目錄路徑
  T5 內文有像 trailer 的 agent 行、但 git 解析不到（不在結尾、或和一般文字混在同一段）
"""

import re
import subprocess
import sys

ALLOWED = {"agent-model", "agent-harness", "agent-session", "agent-prompt-sha256"}
RUN_ID = re.compile(r"^run-[0-9a-f]{4,12}$")
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
HOME = re.compile(r"(/Users/|/home/|[A-Za-z]:\\Users\\)")
LOOKS_LIKE = re.compile(r"^(Agent-[A-Za-z-]+)\s*:", re.I | re.M)


def parse(msg: str, repo: str) -> list[tuple[str, str]]:
    out = subprocess.run(["git", "-C", repo, "interpret-trailers", "--parse"], input=msg, capture_output=True, text=True, check=True).stdout
    return [tuple(s.strip() for s in line.split(":", 1)) for line in out.splitlines() if ":" in line]  # type: ignore[misc]


def lint(msg: str, repo: str) -> list[str]:
    errs = []
    trailers = parse(msg, repo)
    keys = {k.lower() for k, _ in trailers}
    agent_keys = {k for k in keys if k.startswith("agent-")}
    for k in sorted(agent_keys - ALLOWED):
        errs.append(f"T1 不認得的 trailer key: {k}")
    if agent_keys and "agent-model" not in keys:
        errs.append("T2 有 Agent-* trailer 卻沒有 Agent-Model")
    for k, v in trailers:
        if k.lower() == "agent-session" and not RUN_ID.match(v):
            why = "原始 UUID" if UUID.search(v) else "格式不符"
            errs.append(f"T3 Agent-Session 不是不透明 run id（{why}）: {v[:12]}…")
        if HOME.search(v):
            errs.append(f"T4 {k} 的值含家目錄路徑")
    if not agent_keys and LOOKS_LIKE.search(msg):
        errs.append("T5 內文有 Agent-* 行，但 git 不認為它在結尾的 trailer 區塊（查詢與統計都看不到）")
    return errs


def main() -> int:
    if sys.argv[1] == "--repo":
        repo = sys.argv[2]; rng = sys.argv[3] if len(sys.argv) > 3 else "HEAD"
        shas = subprocess.run(["git", "-C", repo, "rev-list", "--reverse", rng], capture_output=True, text=True, check=True).stdout.split()
        bad = 0
        for sha in shas:
            msg = subprocess.run(["git", "-C", repo, "log", "-1", "--format=%B", sha], capture_output=True, text=True, check=True).stdout
            errs = lint(msg, repo)
            print(f"{sha[:7]} {'OK' if not errs else 'FAIL'}")
            for e in errs:
                print(f"    {e}")
            bad += bool(errs)
        return 1 if bad else 0
    errs = lint(open(sys.argv[1], encoding="utf-8").read(), ".")  # git 跑 hook 時 cwd 是工作樹根目錄
    for e in errs:
        print(e, file=sys.stderr)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
