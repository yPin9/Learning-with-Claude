"""astropy__astropy-12907：把 test_separable[compound_modelN-resultN] 的 N 對回 compound_models 字典的鍵。

用法：python -I param_map.py <SWE-bench rows JSON> <base 版 test_separable.py 的鍵（JSON）或原始 .py 檔>
目的：看清楚 PASS_TO_PASS 不等於「原本就有的測試」——test_patch 新增的參數組合裡，修前就會過的也算 P2P。
pytest 的 parametrize 依 compound_models.values() 的順序編號，所以第 N 組 = 字典的第 N 個鍵。
"""

import json
import re
import sys

rows, base = sys.argv[1], sys.argv[2]
row = json.load(open(rows, encoding="utf-8"))["rows"][0]["row"]
if base.endswith(".py"):  # CH36_FETCH=1：從 GitHub 抓回來的原始檔
    base_keys = re.findall(r"^    '(cm\d+)':", open(base, encoding="utf-8").read(), re.M)
else:  # 離線：凍結的鍵清單
    base_keys = json.load(open(base, encoding="utf-8"))["keys"]
added = re.findall(r"^\+    '(cm\d+)':", row["test_patch"], re.M)
keys = base_keys + added
as_list = lambda v: json.loads(v) if isinstance(v, str) else v  # noqa: E731
f2p, p2p = set(as_list(row["FAIL_TO_PASS"])), set(as_list(row["PASS_TO_PASS"]))
print(f"base 版字典的鍵：{base_keys}；test_patch 新增：{added}")
for i, k in enumerate(keys):
    tid = f"astropy/modeling/tests/test_separable.py::test_separable[compound_model{i}-result{i}]"
    where = "F2P" if tid in f2p else "P2P" if tid in p2p else "（兩邊都沒有）"
    print(f"  compound_model{i:<2} = {k:<5} {'新增' if k in added else '原有'}  → {where}")
