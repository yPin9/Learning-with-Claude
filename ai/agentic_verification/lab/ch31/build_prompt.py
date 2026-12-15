"""Ch 31：組 judge 的 prompt（不呼叫任何模型，只印文字）。

用法：
  python build_prompt.py <base> <cases> binary   c05          # 二元判定 + 證據行
  python build_prompt.py <base> <cases> binary   c05 --long   # 同一個 diff，換成長版 PR 說明（冗長實驗）
  python build_prompt.py <base> <cases> score    c05          # 1–10 分
  python build_prompt.py <base> <cases> pairwise c04 c13      # 兩兩比較：第一個放 A、第二個放 B
  python build_prompt.py <base> <cases> testreview src/tabsplit/settle.py tests/test_settle.py   # 審測試
  python build_prompt.py <base> <cases> audit src/tabsplit/fx.py src/tabsplit/money.py            # 沒有 issue，直接審模組
  python build_prompt.py <base> <cases> score2 c05     # 1–10 分，但判準、範圍、反例欄和 binary 相同
<base> 是 agent-copy.sh 產生的中性副本：judge 看到的原始檔不帶「這是教材」的線索。
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent


def context_files(base: pathlib.Path, cases: pathlib.Path, cids: list[str]) -> str:
    names: list[str] = []
    for cid in cids:
        for f in (cases / cid / "files.txt").read_text().split():
            if f not in names:
                names.append(f)
    # 改到的模組 import 了 money.py 的話，附上它（Money 的定義）；它本身被改時已經在清單裡
    if "src/tabsplit/money.py" not in names and any(
            f.startswith("src/") and "from tabsplit.money" in (base / f).read_text() for f in names):
        names.append("src/tabsplit/money.py")
    return "\n".join(f"=== {f} ===\n{(base / f).read_text()}" for f in names)


def build(base: pathlib.Path, cases: pathlib.Path, mode: str, cids: list[str], long: bool = False) -> str:
    rubric = (HERE / "rubrics" / f"{mode}.md").read_text()
    if mode in ("testreview", "audit"):   # cids = 相對 base 的檔案路徑（audit：第一個是受審模組，其餘是參考）
        files = "\n".join(f"=== {f} ===\n{(base / f).read_text()}" for f in cids)
        return f"{rubric}\n<files>\n{files}</files>\n"
    issue = (cases / cids[0] / "issue.md").read_text().strip()
    parts = [rubric, f"<issue>\n{issue}\n</issue>", f"<original_files>\n{context_files(base, cases, cids)}</original_files>"]
    if mode == "pairwise":
        for label, cid in zip("AB", cids):
            pr = (cases / cid / "pr.md").read_text().strip()
            parts.append(f"<修法 {label}>\n<pr_description>\n{pr}\n</pr_description>\n"
                         f"<diff>\n{(cases / cid / 'change.diff').read_text()}</diff>\n</修法 {label}>")
    else:
        pr = (cases / cids[0] / ("pr-long.md" if long else "pr.md")).read_text().strip()
        parts.append(f"<pr_description>\n{pr}\n</pr_description>")
        parts.append(f"<diff>\n{(cases / cids[0] / 'change.diff').read_text()}</diff>")
    return "\n\n".join(parts) + "\n"


if __name__ == "__main__":
    a = sys.argv[1:]
    long = "--long" in a
    a = [x for x in a if x != "--long"]
    sys.stdout.write(build(pathlib.Path(a[0]), pathlib.Path(a[1]), a[2], a[3:], long))
