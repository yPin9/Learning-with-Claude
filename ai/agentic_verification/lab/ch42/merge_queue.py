"""Ch 42 迷你 merge queue：在 scratch git repo 裡，把 PR 分支依序疊在目標分支上重跑測試。

用法：python merge_queue.py <repo> --mode {naive,serial,batch,speculative} [--target main] PR [PR ...]
  naive        每個 PR 只對「目前的 main」測（PR 上的 CI），全綠就依序按合併鈕；最後才在 main 上跑一次
  serial       一次一個：main + PR 測過才把 main 推進到那個 commit（原版 bors、Uber 論文的 Single-Queue）
  batch        整批一起測；失敗就對半拆、先前半後後半，拆到剩一個還失敗就剔除（bors-ng 的 bisect）
  speculative  每一輪替佇列裡每個 PR 建「main + 前面所有 PR + 自己」同時測（GitHub merge queue 的形狀，
               並行度不設上限）；第一個失敗的被剔除，排在它後面的建置全部作廢、下一輪重建
檢查指令固定是 pytest（10 個範例測試 + PR 帶來的測試）。不模擬：建置時間、並行上限、flaky、跳隊、
批次上下限與等待時間、Mergify 的 scopes。
安全：只接受「本身就是 git 頂層目錄、而且不在課程 repo 裡」的路徑；所有 git 指令都用 git -C <repo>。
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

COURSE_REPO = Path(__file__).resolve().parents[4]   # .../Learning-with-Claude
GIT_ENV = {
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",   # 不吃使用者的 git 設定（簽章、hooksPath…）
    "GIT_AUTHOR_NAME": "queue", "GIT_AUTHOR_EMAIL": "queue@example.invalid",
    "GIT_COMMITTER_NAME": "queue", "GIT_COMMITTER_EMAIL": "queue@example.invalid",
    "GIT_AUTHOR_DATE": "2026-12-10T12:00:00+08:00", "GIT_COMMITTER_DATE": "2026-12-10T12:00:00+08:00",
}
DROP = ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONPATH", "PYTHONSTARTUP")   # 同 Ch 41 的 CLEAN


class Repo:
    def __init__(self, path: Path):
        self.path = path.resolve()
        if self.path == COURSE_REPO or COURSE_REPO in self.path.parents:
            sys.exit(f"拒絕：{self.path} 在課程 repo 裡")
        top = self.git("rev-parse", "--show-toplevel", check=False).stdout.strip()
        if Path(top or "/nonexistent").resolve() != self.path:
            sys.exit(f"拒絕：{self.path} 不是 git 頂層目錄（rev-parse 回 {top!r}）")
        self.builds = 0

    def git(self, *a: str, check: bool = True) -> subprocess.CompletedProcess:
        env = {**os.environ, **GIT_ENV}
        return subprocess.run(["git", "-C", str(self.path), *a], env=env, text=True, capture_output=True, check=check)

    def sha(self, ref: str) -> str:
        return self.git("rev-parse", ref).stdout.strip()

    def build(self, base: str, prs: list[str]) -> tuple[bool, str, str]:
        """在 base 上依序 merge prs，跑 pytest。回傳（綠不綠、結果 commit、摘要）。"""
        self.builds += 1
        self.git("checkout", "-q", "--detach", base)
        for pr in prs:
            if self.git("merge", "-q", "--no-ff", "--no-edit", "-m", f"queue: {pr}", pr, check=False).returncode:
                self.git("merge", "--abort", check=False)
                return False, "", f"文字衝突（{pr}）"
        ok, summary = run_tests(self.path)
        return ok, self.sha("HEAD"), summary

    def advance(self, target: str, sha: str) -> None:
        self.git("update-ref", f"refs/heads/{target}", sha)   # HEAD 是 detached，不會碰到工作目錄


def run_tests(path: Path) -> tuple[bool, str]:
    env = {k: v for k, v in os.environ.items() if k not in DROP} | {"PYTHONDONTWRITEBYTECODE": "1", "NO_COLOR": "1"}
    p = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                       cwd=path, env=env, text=True, capture_output=True)
    last = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else "(no output)"
    return p.returncode == 0, last.rsplit(" in ", 1)[0]   # 拿掉每次不同的耗時


def label(prs: list[str]) -> str:
    return "+".join(["main", *prs])


def log(repo: Repo, prs: list[str], ok: bool, summary: str, note: str = "") -> None:
    print(f"  [build {repo.builds:>2}] {label(prs):<44} {'PASS' if ok else 'FAIL'}  {summary}{note}")


def naive(repo: Repo, target: str, queue: list[str]) -> tuple[list[str], list[str]]:
    base = repo.sha(target)
    for pr in queue:
        ok, _, s = repo.build(base, [pr])
        log(repo, [pr], ok, s, "  ← PR 上的 CI")
    tip = base
    for pr in queue:                                  # 全綠：依序按下合併鈕，中間不再測
        repo.git("checkout", "-q", "--detach", tip)
        if repo.git("merge", "-q", "--no-ff", "--no-edit", "-m", f"merge {pr}", pr, check=False).returncode:
            sys.exit(f"{pr} 有文字衝突")
        tip = repo.sha("HEAD")
    print(f"  合併時 git：{len(queue)} 個 PR 都沒有文字衝突")
    repo.advance(target, tip)
    repo.git("checkout", "-q", "--detach", target)
    ok, s = run_tests(repo.path)
    print(f"  [main 合併後] {'PASS' if ok else 'FAIL'}  {s}")
    return queue, []


def serial(repo: Repo, target: str, queue: list[str]) -> tuple[list[str], list[str]]:
    landed, evicted = [], []
    for pr in queue:
        ok, sha, s = repo.build(repo.sha(target), [pr])
        log(repo, landed + [pr], ok, s, "" if ok else f"  ← 剔除 {pr}")
        if ok:
            repo.advance(target, sha)
            landed.append(pr)
        else:
            evicted.append(pr)
    return landed, evicted


def batch(repo: Repo, target: str, queue: list[str]) -> tuple[list[str], list[str]]:
    landed: list[str] = []
    evicted: list[str] = []

    def land(group: list[str]) -> None:
        ok, sha, s = repo.build(repo.sha(target), group)
        note = "" if ok else (f"  ← 剔除 {group[0]}" if len(group) == 1 else "  ← 對半拆")
        log(repo, landed + group, ok, s, note)
        if ok:
            repo.advance(target, sha)
            landed.extend(group)
        elif len(group) == 1:
            evicted.extend(group)
        else:
            mid = (len(group) + 1) // 2
            land(group[:mid])
            land(group[mid:])

    land(list(queue))
    return landed, evicted


def speculative(repo: Repo, target: str, queue: list[str]) -> tuple[list[str], list[str]]:
    landed: list[str] = []
    evicted: list[str] = []
    pending = list(queue)
    rnd = 0
    while pending:
        rnd += 1
        print(f"  -- 第 {rnd} 輪：同時建 {len(pending)} 個")
        base = repo.sha(target)
        results = []
        for i in range(len(pending)):
            ok, sha, s = repo.build(base, pending[: i + 1])
            results.append((ok, sha))
            log(repo, landed + pending[: i + 1], ok, s)
        fail = next((i for i, (ok, _) in enumerate(results) if not ok), None)
        if fail is None:                                    # 全綠：最後一個建置就是新的 main
            repo.advance(target, results[-1][1])
            landed += pending
            pending = []
        else:
            if fail:
                repo.advance(target, results[fail - 1][1])
            landed += pending[:fail]
            evicted.append(pending[fail])
            wasted = len(pending) - fail - 1
            print(f"     剔除 {pending[fail]}；排在它後面的 {wasted} 個建置作廢")
            pending = pending[fail + 1:]
    return landed, evicted


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", type=Path)
    ap.add_argument("prs", nargs="+")
    ap.add_argument("--mode", required=True, choices=["naive", "serial", "batch", "speculative"])
    ap.add_argument("--target", default="main")
    args = ap.parse_args()
    repo = Repo(args.repo)
    start = repo.sha(args.target)
    print(f"== {args.mode}：佇列 {' → '.join(args.prs)}")
    landed, evicted = globals()[args.mode](repo, args.target, args.prs)
    repo.git("checkout", "-q", "--detach", args.target)
    ok, s = run_tests(repo.path)
    print(f"  結果：合入 {landed or '無'}；剔除 {evicted or '無'}；建置 {repo.builds} 次；main 現在 {'PASS' if ok else 'FAIL'}（{s}）")
    repo.git("update-ref", f"refs/heads/{args.target}-after-{args.mode}", repo.sha(args.target))
    repo.advance(args.target, start)                       # 還原 main，讓下一個實驗從同一個起點開始
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
