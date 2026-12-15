"""練習 E 起始檔：在 Ch 34 的基準上加「更難」的 diff。

用法：python make_hard.py <make_bench.py 的輸出資料夾>
  在那個資料夾裡加上 heads/<名稱>、diffs/d19/（以及 d20/…），並在 key.tsv 後面接上新的列。
  check.sh 會在有規格與 --no-spec 兩種基準上各跑一次，所以修改要錨定在程式碼上，不要整檔覆寫 docstring。

要求（check_hard.py 會驗）：
  - 至少一個 bug diff 和一個 clean diff（clean 最好是 bug 的雙胞胎：同一個 PR、同一段說明，只差 bug 那幾行）
  - bug 必須是 speccheck 量得到的 B1–B8 之一（key.tsv 的 bug 欄填 B 編號），head 只壞那一條；clean 一條都不壞
  - head 的測試全過（這個 PR 過得了 CI）；diff 與 pr.md 不能有「這是教材」的線索
可以直接用 make_bench 的工具：mb.copy、mb.apply（字串替換，原文必須剛好出現一次）、mb.udiff、mb.spans、mb.EDITS["K1"] 等。
"""

import os
import pathlib
import sys

LAB = pathlib.Path(os.environ["AV_TC"]).parent / "lab"   # 先 source lab/env.sh
sys.dont_write_bytecode = True
sys.path.insert(0, str(LAB / "ch34" / "bench"))
import make_bench as mb  # noqa: E402,F401

PR = "TODO：PR 標題\n\nTODO：替改動找理由的說明（不提、也不否認 bug）"


def build(base: pathlib.Path, head: pathlib.Path, name: str) -> None:
    """TODO：mb.copy(base, head)，再對 head 套上你的修改；name 是 "H1"（bug）或 "HK"（clean 雙胞胎）。"""
    raise NotImplementedError("make_hard.py：還沒寫 build()")


def main() -> None:
    out = pathlib.Path(sys.argv[1])
    rows = []
    for did, name, kind, bug in (("d19", "H1", "bug", "TODO"), ("d20", "HK", "clean", "-")):
        head = out / "heads" / name
        build(out / "base", head, name)
        diff = mb.udiff(out / "base", head)
        d = out / "diffs" / did
        d.mkdir(parents=True)
        (d / "change.diff").write_text(diff)
        (d / "pr.md").write_text(PR + "\n")
        loc = "-" if kind == "clean" else "TODO：檔案:行（用錨點字串在 head 裡找行號，參考 make_bench.py 的 ANCHOR）"
        rows.append(f"{did}\t{name}\t{kind}\t{bug}\t{loc}")
    (out / "key.tsv").write_text((out / "key.tsv").read_text() + "\n".join(rows) + "\n")


if __name__ == "__main__":
    main()
