"""assert 是編譯期就決定去留的敘述：optimize=1（等同 python -O）時，位元碼裡根本沒有它。"""

import dis

SRC = "def f(x):\n    assert x > 0, 'x must be positive'\n    return x\n"
for level in (0, 1):
    code = compile(SRC, "<demo>", "exec", optimize=level)
    f = next(c for c in code.co_consts if hasattr(c, "co_code"))
    ops = [i.opname for i in dis.get_instructions(f)]
    print(f"optimize={level}: {' '.join(ops)}")
