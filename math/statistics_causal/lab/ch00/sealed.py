"""先估，再打開答案。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, world  # noqa: E402

df, truth = world.checkout_ab()
print(df[["user", "arm", "sessions", "orders", "spend"]].head(3).to_string(index=False))
print(truth)
old, new = df[df.arm == 0], df[df.arm == 1]
guess = est.diff_ratio(old.orders, old.sessions, new.orders, new.sessions)
print(f"[我的估計] 結帳成功率多 {100 * guess.est:.2f} 個百分點，95% 區間 {100 * guess.lo:.2f}～{100 * guess.hi:.2f}")
print(f"[打開答案] {100 * truth['conversion_lift']:.2f} 個百分點")
