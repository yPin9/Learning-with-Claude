"""第一張投影片的重算，當作開頭。其餘六個自己加。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ring import FIRST, LAST, load

d = load(); m, c = d["m"], d["c"]
print(f"月費合計 {FIRST} {m[FIRST].sum():,} 元（{(m[FIRST] > 0).sum()} 家）→ {LAST} {m[LAST].sum():,} 元（{(m[LAST] > 0).sum()} 家），{m[LAST].sum() / m[FIRST].sum():.1f} 倍")
