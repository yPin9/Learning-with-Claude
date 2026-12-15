"""Ch 2：把一個測試檔分別跑在「有 bug 的 allocate」和「修好的 allocate」上，替每個測試分類。

用法：python classify.py <測試檔> <有 bug 的 tabsplit 副本> <修好的 tabsplit 副本>

             修好版 通過             修好版 失敗
 bug 版 通過  不分辨（兩邊都過）      鎖住 bug（期望值抄自 bug）
 bug 版 失敗  抓到 bug（期望值來自規格） 測試本身錯

XFAIL（標了 @pytest.mark.xfail、而且如預期失敗）在 CI 上不算紅燈，所以歸在「通過」那一列，另外標出來。
strict=True 的 xfail 如果意外通過，pytest 回報 FAILED。
"""

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

test_file, buggy, fixed = (pathlib.Path(p).resolve() for p in sys.argv[1:4])


def outcomes(src_root: pathlib.Path) -> dict[str, str]:
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(test_file, tmp)
        env = {**os.environ, "PYTHONPATH": str(src_root / "src")}
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-rA", "-p", "no:cacheprovider",
                            test_file.name], check=False, cwd=tmp, env=env, capture_output=True, text=True)
    return {m[2]: m[1] for m in re.finditer(r"^(PASSED|FAILED|ERROR|XFAIL|XPASS) \S+::(\S+)", r.stdout, re.MULTILINE)}


a, b = outcomes(buggy), outcomes(fixed)
LABEL = {("PASSED", "PASSED"): "不分辨", ("PASSED", "FAILED"): "鎖住 bug",
         ("FAILED", "PASSED"): "抓到 bug", ("FAILED", "FAILED"): "測試本身錯",
         ("XFAIL", "FAILED"): "鎖住 bug（xfail strict）", ("XFAIL", "XFAIL"): "不分辨（xfail）"}
counts: dict[str, int] = {}
for name in a:
    label = LABEL.get((a[name], b.get(name, "?")), "其他")
    counts[label] = counts.get(label, 0) + 1
    if label != "不分辨":                  # 兩邊都過的測試太多，只印會分辨的
        print(f"  {name:<58} bug 版 {a[name]:<7} 修好版 {b.get(name, '?'):<7} → {label}")
print(f"共 {len(a)} 個測試：" + "、".join(f"{k} {v}" for k, v in counts.items()))
