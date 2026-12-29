"""報告二：店家專業攝影。照清單問三題，數字各變成多少。"""
import numpy as np
from common import EFFECT, compare, even, stores, txt

df = stores()
listed = df[~(df.photo & df.shut)]            # 報告的做法：有照片的名單從「現在營業中的店」撈，停業的不在裡面
line = df[df["apply"]]
rows = [("報告的數字", compare(listed, "before", "after"), len(listed)),
        ("停業的店兩邊都算", compare(df, "before", "after"), len(df)),
        ("只跟報了名、還在排隊的店比", compare(line, "before", "after"), len(line))]
print(f"[名單] {len(df):,} 家店，{len(line):,} 家報名，拍了 {df.photo.sum()} 家，其中 {int((df.photo & df.shut).sum())} 家後來停業，報告裡看不到")
print(f"[估計] 有拍的比沒拍的多成長幾個百分點；打平點 {even():.1f}")
print(txt.table([[n, f"{k:,}", f"{e.est:+.1f}", f"{e.lo:+.1f}～{e.hi:+.1f}"] for n, e, k in rows], ["怎麼比", "店數", "估計", "95% 區間（以區為單位）"]))
a, b = compare(df, "earlier", "before"), compare(line, "earlier", "before")
print("[拍照之前的八週，同樣的比法] 那時沒有照片，應該是 0")
print(txt.table([["跟全部沒拍的店比", f"{a.est:+.1f}", f"{a.lo:+.1f}～{a.hi:+.1f}"], ["跟排隊中的店比", f"{b.est:+.1f}", f"{b.lo:+.1f}～{b.hi:+.1f}"]], ["怎麼比", "估計", "95% 區間"]))
w = compare(line, "before", "after", False)
print(f"[標準誤的單位] 排隊那一列：當成一家一家排 {w.se:.1f}，以區為單位 {rows[2][1].se:.1f}")
print(f"[打開答案] 照片的真效果 {100 * EFFECT:+.0f}%")
S = [(compare(d[~(d.photo & d.shut)], "before", "after").est, compare(d[d["apply"]], "before", "after").est) for d in (stores(1_000 + s) for s in range(200))]
m, sd = np.mean(S, 0), np.std(S, 0)
print(f"[換 200 組種子] 報告的比法 平均 {m[0]:+.1f}、晃動 {sd[0]:.1f}；跟排隊的店比 平均 {m[1]:+.1f}、晃動 {sd[1]:.1f}")
