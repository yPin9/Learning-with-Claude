"""倖存者 x_parse_line__mutmut_3（partition → rpartition）在「沒有 for 子句」的輸入上和原版不同嗎？"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1], "mutants", "src")))
from tabsplit import parse as p  # noqa: E402

for line in ["alice paid 12.50 USD for bob", "alice paid 12.50 USD"]:
    for f in (p.x_parse_line__mutmut_orig, p.x_parse_line__mutmut_3):
        try:
            out = repr(f(line).weights)
        except ValueError as e:
            out = f"ValueError: {e}"
        print(f"{f.__name__:<26} {line!r:<32} {out}")
