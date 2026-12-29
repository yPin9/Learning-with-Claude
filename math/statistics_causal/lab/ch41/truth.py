"""第四張卡全部打勾的那份報告，打開答案。"""
from common import world

df, answer = world.dispatch()
new, old = df.orders_new, df.orders - df.orders_new
a, b = (df.minutes_new * new).sum() / new.sum(), (df.minutes_old * old).sum() / old.sum()
o = answer.open()
print(f"[報告] {df.orders.sum():,} 張單，新法 − 舊法 {a - b:+.2f} 分鐘")
print(f"[答案] 全部用新法 {o['all_new']:.1f} 分、全部用舊法 {o['all_old']:.1f} 分，差 {o['total_effect']:+.1f} 分鐘")
