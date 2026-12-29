"""文字圖表。中文字佔兩格，對齊都照顯示寬度算。"""
import unicodedata

import numpy as np


def width(s):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in str(s))


def pad(s, w, right=False):
    s, gap = str(s), " " * max(0, w - width(s))
    return gap + s if right else s + gap


def table(rows, header=None, indent=2):
    """第一欄靠左，其餘靠右。rows 是字串的清單。"""
    rows = [[str(c) for c in r] for r in rows]
    full = ([list(map(str, header))] if header else []) + rows
    ws = [max(width(r[j]) for r in full) for j in range(len(full[0]))]
    return "\n".join(" " * indent + "  ".join(pad(c, ws[j], right=j > 0) for j, c in enumerate(r)).rstrip() for r in full)


def hist(x, bins=12, lo=None, hi=None, cols=40, mark=None, fmt="{:>8.1f}"):
    """橫向直方圖。超出 [lo, hi] 的併進頭尾兩格。mark 是 {標籤: 位置}。"""
    x = np.asarray(x, float)
    lo = x.min() if lo is None else lo
    hi = x.max() if hi is None else hi
    edges = np.linspace(lo, hi, bins + 1)
    counts = np.histogram(np.clip(x, lo, hi), edges)[0]
    out = []
    for i, c in enumerate(counts):
        last = i == bins - 1
        tag = [k for k, v in (mark or {}).items() if edges[i] <= v < edges[i + 1] or (last and v >= edges[-1])]
        bar = "█" * int(round(cols * c / counts.max()))
        label = fmt.format(edges[i]) + ("+" if last and x.max() > hi else " ")
        out.append(f"{label}│{bar} {100 * c / len(x):.1f}%" + (f"  ← {'、'.join(tag)}" if tag else ""))
    return "\n".join(out)


def bars(items, cols=36, fmt="{:.2f}"):
    """items 是 [(標籤, 數值)]，數值要 ≥ 0。"""
    w, top = max(width(k) for k, _ in items), max(v for _, v in items) or 1
    return "\n".join(f"  {pad(k, w)} │{'█' * int(round(cols * v / top))} {fmt.format(v)}" for k, v in items)


def line(series, rows=10, cols=60, vline=None, fmt="{:>8.1f}"):
    """series 是 {單一字元: 數列}，等長。每一欄取該段平均；vline 是分界的索引。"""
    n = len(next(iter(series.values())))
    cols = min(cols, n)
    cut = np.linspace(0, n, cols + 1).astype(int)
    ys = {k: np.array([np.mean(np.asarray(v, float)[a:b]) for a, b in zip(cut, cut[1:])]) for k, v in series.items()}
    lo, hi = min(v.min() for v in ys.values()), max(v.max() for v in ys.values())
    span = (hi - lo) or 1
    grid = [[" "] * cols for _ in range(rows)]
    if vline is not None:
        c = min(int(np.searchsorted(cut, vline, "right")) - 1, cols - 1)
        for r in grid:
            r[c] = "┊"
    for k, v in ys.items():
        for c, y in enumerate(v):
            grid[rows - 1 - int(round((y - lo) / span * (rows - 1)))][c] = k
    side = [fmt.format(hi if i == 0 else lo) if i in (0, rows - 1) else " " * len(fmt.format(lo)) for i in range(rows)]
    return "\n".join(f"{s} │{''.join(r)}".rstrip() for s, r in zip(side, grid))


def forest(items, lo=None, hi=None, cols=44, ref=0.0, fmt="{:+.2f}", truth=None):
    """森林圖。items 是 [(標籤, 估計, 下界, 上界)]；ref 畫 │，truth 畫 ┊。"""
    lo = min([i[2] for i in items] + [ref] + ([truth] if truth is not None else [])) if lo is None else lo
    hi = max([i[3] for i in items] + [ref] + ([truth] if truth is not None else [])) if hi is None else hi
    at = lambda v: int(round((min(max(v, lo), hi) - lo) / ((hi - lo) or 1) * (cols - 1)))
    w, out = max(width(i[0]) for i in items), []
    for name, est, a, b in items:
        row = [" "] * cols
        row[at(ref)] = "│"
        if truth is not None:
            row[at(truth)] = "┊"
        for c in range(at(a), at(b) + 1):
            row[c] = "─"
        row[at(est)] = "●"
        out.append(f"  {pad(name, w)}  {''.join(row)}  {fmt.format(est)}（{fmt.format(a)}～{fmt.format(b)}）")
    note = f"│＝{ref:.3g}" + (f"，┊＝真值 {fmt.format(truth)}" if truth is not None else "")
    return "\n".join(out + [f"  {' ' * w}  {note}"])


def scatter(x, y, rows=14, cols=56, vline=None):
    """點密度圖：· 少、∘ 中、● 多。"""
    x, y = np.asarray(x, float), np.asarray(y, float)
    h, xe, _ = np.histogram2d(x, y, bins=(cols, rows))
    cuts = np.quantile(h[h > 0], [0.5, 0.85])
    ch = lambda v: " " if v == 0 else "·" if v <= cuts[0] else "∘" if v <= cuts[1] else "●"
    grid = [[ch(h[c, r]) for c in range(cols)] for r in reversed(range(rows))]
    if vline is not None:
        c = min(max(int(np.searchsorted(xe, vline)) - 1, 0), cols - 1)
        for r in grid:
            r[c] = "┊" if r[c] == " " else r[c]
    return "\n".join(f"{(f'{y.max():.1f}' if i == 0 else f'{y.min():.1f}' if i == rows - 1 else ''):>8} │{''.join(r)}".rstrip() for i, r in enumerate(grid)) \
        + f"\n{'':>8} └{'─' * cols}\n{'':>10}{x.min():.1f}{'':>{max(1, cols - 12)}}{x.max():.1f}"
