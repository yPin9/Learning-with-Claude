"""目標設在哪裡：從漏斗往回算地板（看得出來）、天花板（到得了）、槓桿（30 人日搆得到）。資料是合成的。"""
import math
from collections import Counter
from metrics import A

n = len(A)
sent = sum(a["sent"] for a in A)
ok = sum(a["ok"] for a in A)
clean = sum(a["ok"] and not a["err"] for a in A)
first = Counter(a["first"] for a in A if a["err"])
won = Counter(a["first"] for a in A if a["err"] and a["ok"])

print("[這四週，每一次打開表單的下場]")
print(f"  打開 {n}")
print(f"  ├─ 沒送出就離開       {n - sent:>5}  {(n - sent) / n:5.1%}")
for c in ("E-4012", "E-4090"):
    print(f"  ├─ 第一個錯是 {c}  {first[c]:>5}  {first[c] / n:5.1%}   最後訂到 {won[c]}（{won[c] / first[c]:.1%}），沒訂到 {first[c] - won[c]}")
print(f"  └─ 沒出過錯就訂到     {clean:>5}  {clean / n:5.1%}")

print("[地板] 變化要多大，才不會被當成雜訊")
p = ok / n
se = math.sqrt(p * (1 - p) / n)
for name, x in (("訂房完成率", p), ("無錯完成率", clean / n)):
    d = 1.96 * math.sqrt(2 * x * (1 - x) / n)
    print(f"  {name} {x:.1%}：前後各四週、流量不變，差距要超過 {d * 100:.1f} 個百分點")
m = [a for a in A if a["device"] == "mobile"]
pm = sum(a["ok"] for a in m) / len(m)
print(f"  只看手機 {pm:.1%}（{len(m)} 次）：差距要超過 {1.96 * math.sqrt(2 * pm * (1 - pm) / len(m)) * 100:.1f} 個百分點")

print("[天花板] 送出之後的問題全部消失，但送出前離開的人一個都沒回來")
print(f"  {sent}/{n} = {sent / n:.1%}")

# 槓桿：格式錯誤被擋在送出之前的人，時段仍然可能被占。沒有格式錯誤的人，撞期的比例拿現況估。
hit = first["E-4090"] / (clean + first["E-4090"])
rescue = won["E-4090"] / first["E-4090"]
pass_clean, pass_ok = 1 - hit, (1 - hit) + hit * rescue
print("[槓桿] 假設某個比例的 E-4012 在送出前就被擋下（比例是假設）")
print(f"  被擋下的人還是可能撞期：現況 {hit:.1%} 撞期，撞期後 {rescue:.1%} 訂到 → 一次就成 {pass_clean:.1%}，最後訂到 {pass_ok:.1%}")
print("  擋下比例   訂房完成率   無錯完成率   四週多訂到")
for f in (0.25, 0.5, 0.75, 1.0):
    k = f * first["E-4012"]
    gain = k * (pass_ok - won["E-4012"] / first["E-4012"])
    print(f"  {f:>7.0%}   {(ok + gain) / n:>10.1%}   {(clean + k * pass_clean) / n:>10.1%}   {gain:>8.0f}")
print("  另外，撞期後訂到的比例如果從 46.9% 提高（替代時段，同樣是假設）：")
for r in (0.6, 0.75):
    print(f"  → {r:.0%}：訂房完成率 {(ok + first['E-4090'] * (r - rescue)) / n:.1%}，無錯完成率不變")
err = sent - clean
S, F, R = sent / n, clean / sent, (ok - clean) / err
print("[拆成三段] 完成率 ＝ 送出率 ×（一次就成 ＋ 出過錯 × 救回率）")
print(f"  {S:.1%} ×（{F:.1%} ＋ {1 - F:.1%} × {R:.1%}）＝ {S * (F + (1 - F) * R):.1%}")
f = lambda s, c, r: s * (c + (1 - c) * r)
for name, v in (("送出率", f(S + .05, F, R)), ("一次就成", f(S, F + .05, R)), ("救回率", f(S, F, R + .05))):
    print(f"  只有{name}多 5 個百分點 → 完成率 {v:.1%}")
