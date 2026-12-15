"""Ch 16：matrix.py 的「抓到」是一個固定 seed 下的結果。這支腳本換 20 個 seed，量每一對 (property, bug) 的偵測次數。

用法：python rate.py <tabsplit 目錄> <工作目錄>
在「只留 Bk」的變體上跑對應的 property，--hypothesis-seed=0..19，數有幾次失敗。
"""

import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from fixes import make_variant

HERE = pathlib.Path(__file__).resolve().parent
SEEDS = range(20)
PAIRS = [  # (property, bug)
    ("test_A2_inv_equal_weights_within_1", "B1"),
    ("test_P2_rt_text_money_text", "B2"),
    ("test_Px_crash_any_decimal_string", "B8"),
    ("test_Px_crash_any_text", "B8"),
    ("test_F1_model_decimal_half_even", "B3"),
    ("test_F1_mr_finer_currency", "B3"),
    ("test_F2x_rt_same_currency_identity", "B4"),
    ("test_S2_inv_each_transfer_positive", "B5"),
    ("test_L1x_mr_whitespace_after_comma", "B6"),
    ("test_L1x_inv_mutated_line_wellformed", "B6"),
    ("test_L1x_inv_mutated_line_wellformed", "B7"),
]


def main() -> None:
    src, work = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    tdir = work / "tests"
    tdir.mkdir(parents=True)
    for f in ("conftest.py", "test_spec_props.py"):
        (tdir / f).write_text((HERE / "props" / f).read_text())
    variants = {b: make_variant(src, work / f"only-{b}", {b}) for b in sorted({b for _, b in PAIRS})}

    def one(job: tuple[str, str, int]) -> bool:
        test, bug, seed = job
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--hypothesis-seed={seed}",
                            f"test_spec_props.py::{test}"], cwd=tdir, capture_output=True, text=True,
                           env={"PYTHONPATH": str(variants[bug] / "src"), "PATH": "/usr/bin:/bin",
                                "LANG": "C.UTF-8", "CH16_PROFILE": "ch16-rate"})
        return r.returncode == 1          # 1 = 有測試失敗；0 = 全過
    jobs = [(t, b, s) for t, b in PAIRS for s in SEEDS]
    with ThreadPoolExecutor(6) as ex:
        hits = list(ex.map(one, jobs))
    print(f"seed 0–{len(SEEDS) - 1}，每個 property 300 個例子；數字 = 抓到的 seed 數 / {len(SEEDS)}")
    for i, (t, b) in enumerate(PAIRS):
        print(f"{b}  {t:<40} {sum(hits[i * len(SEEDS):(i + 1) * len(SEEDS)]):>2}/{len(SEEDS)}")


if __name__ == "__main__":
    main()
