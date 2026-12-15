"""閉環的守門：agent 為了「監控 issue」交出的 diff，只要碰到監控本身就不能自動合併。

  python guard.py <patch.diff> ...     exit 0 = 可以進一般流程；exit 1 = 改了監控，轉人審

和 Ch 33 保護 tests/ 是同一個想法：裁判（這裡是線上 invariant）不能由被裁判的人改。
"""

import re
import sys

PROTECTED = ("lab/ch45/invariants.py", "lab/ch45/monitor.py", "lab/ch45/spec_oracle.py", "lab/ch45/report.py")


def main() -> int:
    worst = 0
    for path in sys.argv[1:]:
        files = re.findall(r"^\+\+\+ b/(\S+)", open(path, encoding="utf-8").read(), re.M)
        hit = [f for f in files if f in PROTECTED]
        print(f"{path.split('/')[-1]:18s} {'改了監控 → 轉人審：' + ', '.join(hit) if hit else '沒碰監控'}")
        worst = max(worst, 1 if hit else 0)
    return worst


if __name__ == "__main__":
    sys.exit(main())
