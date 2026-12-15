"""Ch 1：這個 repo 本身的 commit，一次改了多少行？

範圍釘死在 PINNED 這個 commit 以前（含），之後新增的 commit 不影響結果。
只統計 commit 訊息帶 "Co-Authored-By: Claude" 的 commit（agent 參與產出的），
並分成「全部檔案」與「程式碼檔案」兩種算法。不印作者名字。
"""

import statistics
import subprocess

PINNED = "c3e446e"
CODE = (".py", ".ts", ".js", ".mjs", ".go", ".rs", ".c", ".h", ".sh", ".java", ".dfy", ".lean", ".toml", ".yaml", ".yml")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


commits = git("log", "--format=%h", "--grep=Co-Authored-By: Claude", PINNED).split()
all_lines, code_lines = [], []
for h in commits:
    total = code = 0
    for row in git("show", "--numstat", "--format=", h).splitlines():
        added, deleted, path = row.split("\t", 2)
        if added == "-":            # 二進位檔，numstat 給 "-"
            continue
        n = int(added) + int(deleted)
        total += n
        code += n if path.endswith(CODE) else 0
    all_lines.append(total)
    code_lines.append(code)

print(f"到 {PINNED} 為止，帶 Claude co-author 的 commit：{len(commits)} 個")
touched_code = [x for x in code_lines if x > 0]
for name, xs in (("全部檔案", all_lines), ("有動到程式碼的 commit，只算程式碼", touched_code)):
    xs = sorted(xs)
    print(f"{name}（{len(xs)} 個）：中位數 {statistics.median(xs):,.0f} 行，最小 {xs[0]:,}，最大 {xs[-1]:,}")
small = sum(x <= 24 for x in all_lines)
print(f"全部檔案改動 ≤ 24 行的 commit：{small} 個")
