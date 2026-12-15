"""練習 E：驗證你加進基準的「更難」diff（key.tsv 裡 d18 之後的列）。和 Ch 34 的 check_bench.py 同一套檢查，只看新的列。

用法：python check_hard.py <make_bench + 你的 make_hard 之後的資料夾>
每一列新 diff 檢查：
  0. head 與 pr.md 沒有「這是教材」的線索（check_bench.CLUE）
  1. change.diff 用 patch -p1 套到 base 的副本上，結果和 heads/<名稱> 逐檔相同
  2. head 跑全部測試（含 diff 新增的）：通過——這個 PR 過得了 CI
  3. speccheck（Ch 31，SPEC_LONG=1）：clean 的 head 一條都不壞；bug 的 head 只壞它的 B 編號該壞的那一條
     （所以新 bug 必須是 speccheck 量得到的 B1–B8 之一；B9–B12 請自己寫重現，這支程式不收）
最後一行印出統計，結束碼 0 = 全部符合；並印出每列的 diff 行數，給 check.sh 判斷「夠不夠大」。
"""

import pathlib
import shutil
import subprocess
import sys
import tempfile

LAB = pathlib.Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(LAB / "ch34" / "bench"))
import check_bench as cb  # noqa: E402

FIRST_NEW = 19


def main() -> None:
    out = pathlib.Path(sys.argv[1]).resolve()
    rows = [l.split("\t") for l in (out / "key.tsv").read_text().splitlines()[1:]]
    new = [r for r in rows if int(r[0][1:]) >= FIRST_NEW]
    if not new:
        print("沒有新的 diff（key.tsv 只有 d01–d18）")
        sys.exit(1)
    bad = 0
    print("id   名稱  種類   B    diff行數  線索  套用  pytest            speccheck 失敗項目")
    with tempfile.TemporaryDirectory() as t:
        for did, name, kind, bug, loc in new:
            head = out / "heads" / name
            d = out / "diffs" / did
            texts = [f.read_text(errors="ignore") for f in head.rglob("*") if f.is_file()] + [(d / "pr.md").read_text()]
            leak = any(cb.CLUE.search(x) for x in texts)
            w = pathlib.Path(t) / did
            shutil.copytree(out / "base", w)
            p = subprocess.run(["patch", "-s", "-p1", "-d", str(w), "-i", str(d / "change.diff")], capture_output=True, text=True)
            applied = p.returncode == 0 and cb.same_tree(w, head)
            ok, line = cb.pytest(head)
            fails = cb.spec(head)
            want = set() if kind == "clean" else cb.EXPECT.get(bug)
            nlines = len((d / "change.diff").read_text().splitlines())
            good = (not leak) and applied and ok and want is not None and fails == want and (kind == "clean" or loc != "-")
            why = "" if good else ("   <-- B 編號不是 speccheck 量得到的" if want is None else "   <-- 不符預期")
            print(f"{did}  {name:<4}  {kind:<5}  {bug:<3}  {nlines:>6}    {'有' if leak else '無'}    {'ok' if applied else 'FAIL':<4}  "
                  f"{line:<16}  {', '.join(sorted(fails)) or '—'}{why}")
            bad += not good
    print(f"新 diff {len(new)} 個（bug {sum(r[2] == 'bug' for r in new)}、clean {sum(r[2] == 'clean' for r in new)}）："
          f"{'全部符合預期' if not bad else f'{bad} 個不符'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
