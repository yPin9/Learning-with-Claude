"""用 commit trailer 統計「哪些變更是 agent 寫的」。

用法：python trailer_stats.py <repo>
只讀 git log，不改 repo。分類規則：
  agent:<model>   最後一段 trailer 有 Agent-Model
  agent:?         只有 Co-authored-by 指向已知 agent 信箱（不知道哪個模型）
  SUSPECT         git 解析不到 trailer，但訊息內文有像 trailer 的 agent 行（格式錯 → 統計會漏）
  human           以上皆非（注意：這只代表「沒申報」，不代表人寫的）
"""

import re
import subprocess
import sys
from collections import defaultdict

AGENT_EMAILS = ("noreply@anthropic.com",)  # 依團隊實際使用的 agent 擴充
LOOKS_LIKE = re.compile(r"^(Agent-[A-Za-z-]+|Co-authored-by)\s*:", re.I | re.M)
PROTECTED = ("tests/", ".github/", "conftest.py")  # 對應 Ch 5 的受保護路徑


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True).stdout


def main(repo: str) -> None:
    fmt = "%H%x1f%h%x1f%an%x1f%(trailers:key=Agent-Model,valueonly,separator=%x2C)%x1f%(trailers:key=Co-authored-by,valueonly,separator=%x3B)%x1f%(trailers:only)%x1f%B%x1e"
    commits = []
    for rec in git(repo, "log", f"--format={fmt}").split("\x1e"):
        rec = rec.strip("\n")
        if not rec:
            continue
        full, short, author, model, coauth, trailers, body = rec.split("\x1f")
        if model:
            cls = f"agent:{model}"
        elif any(e in coauth for e in AGENT_EMAILS):
            cls = "agent:?"
        elif not trailers.strip() and LOOKS_LIKE.search(body):
            cls = "SUSPECT"
        else:
            cls = "human"
        commits.append((full, short, author, cls))

    # --numstat：每個檔案的新增/刪除行數
    stat: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
    cur = None
    for line in git(repo, "log", "--numstat", "--format=@%H").splitlines():
        if line.startswith("@"):
            cur = line[1:]
        elif line.strip():
            add, dele, path = line.split("\t")
            stat[cur].append((int(add), int(dele), path))

    print(f"{'commit':8} {'author':6} {'class':24} {'+':>5} {'-':>4}  protected paths")
    total: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for full, short, author, cls in commits:
        a = sum(s[0] for s in stat[full]); d = sum(s[1] for s in stat[full])
        prot = sorted({p for _, _, p in stat[full] if p.startswith(PROTECTED) or p.endswith(PROTECTED)})
        print(f"{short:8} {author:6} {cls:24} {a:5} {d:4}  {', '.join(prot) if cls != 'human' else ''}")
        t = total[cls]; t[0] += 1; t[1] += a; t[2] += d
    print("\nsummary (commits / +lines / -lines):")
    for cls, (n, a, d) in sorted(total.items()):
        print(f"  {cls:24} {n:2} commits  +{a:<4} -{d}")


if __name__ == "__main__":
    main(sys.argv[1])
