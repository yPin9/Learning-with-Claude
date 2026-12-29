"""打開答案：uv run python -m stlab.reveal card_observational confounding=observed"""
import ast
import sys

from . import world


def main(argv):
    if not argv or argv[0] not in world.CATALOG:
        sys.exit("用法：python -m stlab.reveal 資料名 [參數=值]…\n資料名：" + "、".join(world.CATALOG))
    kw = {}
    for a in argv[1:]:
        k, _, v = a.partition("=")
        try:
            kw[k] = ast.literal_eval(v)
        except (ValueError, SyntaxError):
            kw[k] = v
    _, truth = world.CATALOG[argv[0]](**kw)
    if truth is None:
        sys.exit("這種設計沒有要估的東西")
    for k, v in truth.open().items():
        print(f"{k:<18}{v:.3f}" if isinstance(v, float) else f"{k:<18}{v}")


if __name__ == "__main__":
    main(sys.argv[1:])
