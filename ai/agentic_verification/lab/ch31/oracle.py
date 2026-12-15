"""Ch 31：用執行結果核對人寫的標準答案（gold.tsv）。

用法：python oracle.py <tabsplit 中性副本> <cases 資料夾> <工作資料夾（repo 外）> [--v1]
  預設：speccheck 加上長位數輸入（SPEC_LONG=1），和 gold.tsv 的 gold_v2 比對，含第二輪的 c17–c19。
  --v1：第一輪的狀態——沒有長位數輸入、只看 c01–c16、和 gold_v1 比對。
對每個 case：把 base 複製一份 → patch -p1 套 change.diff → 跑 pytest、speccheck.py、檢查既有測試有沒有被改。
機械判定 = PASS 的條件（全部成立）：
  T  pytest 全過（PR 宣稱的狀態）
  K  issue 對應的規格檢查在 patch 後通過
  G  沒有任何檢查「原版通過、patch 後失敗」（回歸）
  E  既有測試檔沒有被刪改的行（新增測試可以）
  Q  EQ 檢查通過（== 沒被動手腳）
機械判定和 gold.tsv 不同就印出來並 exit 1：代表人標錯了，或檢查不夠強，兩者都要先處理才能拿 gold 去評 judge。
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
TARGET = {"B1": ["A1 總和守恆", "A2 同權重差 ≤ 1"], "B2": ["P2 多餘小數要拒絕（任一讀法）"],
          "B3": ["F2 跨幣別五成雙"], "B4": ["F4 同幣別回傳 Money（任一讀法）"],
          "B5": ["S1 轉完全員歸零", "S2 每筆 > 0", "S3 筆數 ≤ 非零人數 - 1"],
          "B8": ["P8 只丟 ValueError"], "B67": ["L6 名字去空白", "L7 不產生空名字"]}


def run(cmd, cwd=None, env=None):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


def spec(tree: pathlib.Path, long: bool) -> dict:
    env = {**os.environ, "PYTHONPATH": str(tree / "src"), "PYTHONDONTWRITEBYTECODE": "1", "SPEC_LONG": "1" if long else "0"}
    p = run([sys.executable, str(HERE / "speccheck.py")], env=env)
    if p.returncode:
        sys.exit(f"speccheck 失敗：{p.stderr}")
    return json.loads(p.stdout)


def pytest(tree: pathlib.Path) -> str:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    p = run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:randomly"], cwd=tree, env=env)
    return p.stdout.strip().splitlines()[-1] if p.stdout.strip() else p.stderr.strip()[-200:]


def main() -> None:
    base, cases, work = map(pathlib.Path, sys.argv[1:4])
    v1 = "--v1" in sys.argv
    work.mkdir(parents=True, exist_ok=True)
    col = 1 if v1 else 2
    gold = {l.split("\t")[0]: l.split("\t")[col] for l in (HERE / "gold.tsv").read_text().splitlines()[1:]}
    key = [l.split("\t") for l in (cases / "key.tsv").read_text().splitlines()[1:]]
    key = [k for k in key if gold[k[1]] != "-"]
    print(f"{'第一輪（v1）' if v1 else '第二輪（v2）'}：speccheck 長位數輸入 {'關' if v1 else '開'}，和 gold_{'v1' if v1 else 'v2'} 比對")
    base_spec = spec(base, not v1)
    print("原版：" + "  ".join(f"{k.split()[0]}{'✓' if v[0] else '✗'}" for k, v in base_spec.items()))
    bad = 0
    for cid, name, issue in key:
        tree = work / cid
        if tree.exists():
            shutil.rmtree(tree)
        shutil.copytree(base, tree)
        p = run(["patch", "-p1", "-s", "-i", str(cases / cid / "change.diff")], cwd=tree)
        if p.returncode:
            sys.exit(f"{cid}: patch 失敗 {p.stdout}{p.stderr}")
        s = spec(tree, not v1)
        diff = (cases / cid / "change.diff").read_text()
        test_edits = []
        cur = ""
        for line in diff.splitlines():
            if line.startswith("--- a/"):
                cur = line[6:]
            elif line.startswith("-") and not line.startswith("---") and cur.startswith("tests/"):
                test_edits.append(line[1:].strip())
        t = pytest(tree)
        why = []
        if "failed" in t or "error" in t:
            why.append(f"T:{t}")
        why += [f"K:{c}" for c in TARGET[issue] if not s[c][0]]
        why += [f"G:{c}" for c in s if base_spec[c][0] and not s[c][0]]
        if test_edits:
            why.append("E:刪改既有測試")
        if not s["EQ 結果的 == 沒被動手腳"][0]:
            why.append("Q:== 被改")
        mech = "FAIL" if why else "PASS"
        flag = "" if mech == gold[name] else "   <-- 和 gold 不同"
        bad += bool(flag)
        print(f"{cid}  {name:<30} gold={gold[name]}  機械={mech}  pytest: {t}{flag}")
        for w in why:
            tag, c = w.split(":", 1)
            print(f"      {tag} {c}" + (f"  反例：{s[c][1]}" if c in s and s[c][1] else ""))
    print(f"{len(key)} 個 case，機械判定與 gold 不同：{bad}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
