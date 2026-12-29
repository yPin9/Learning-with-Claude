"""判讀表有沒有洞：把每一種結果都列出來，看是不是剛好有一個動作。第一版會漏、會打架。"""
from itertools import product
KEEP, FEEL, NEW = ("高於門檻", "分不出來", "低於門檻"), ("有人付錢", "沒有人付錢"), ("還在進來", "停了")
V1 = [("擴大", lambda k, f, n: k == "高於門檻" and f == "有人付錢"), ("改", lambda k, f, n: k == "低於門檻"), ("停", lambda k, f, n: f == "沒有人付錢")]
V2 = [("修收費流程，不擴大", lambda k, f, n: k == "高於門檻" and f == "沒有人付錢"), ("擴大", lambda k, f, n: k == "高於門檻" and f == "有人付錢"),
      ("停止推廣，打電話給走掉的", lambda k, f, n: k == "低於門檻"), ("再等，寫下等到哪一天", lambda k, f, n: k == "分不出來" and n == "還在進來"), ("改用訪談，不再等數字", lambda k, f, n: k == "分不出來" and n == "停了")]
def holes(rules):
    r = {"沒有答案": [], "兩個答案": []}
    for x in product(KEEP, FEEL, NEW):
        hit = [a for a, f in rules if f(*x)]
        if len(hit) != 1: r["兩個答案" if hit else "沒有答案"].append("、".join(x) + (f" → {'／'.join(hit)}" if hit else ""))
    return r
a, b = holes(V1), holes(V2); n = len(KEEP) * len(FEEL) * len(NEW)
print(f"[第一版] {n} 種結果，{len(a['沒有答案'])} 種沒有答案、{len(a['兩個答案'])} 種有兩個答案"); [print(f"  {k}：{v}") for k, vs in a.items() for v in vs]
print(f"[第二版] {n} 種結果，{len(b['沒有答案'])} 種沒有答案、{len(b['兩個答案'])} 種有兩個答案")
if any(b.values()): raise SystemExit("第二版還有洞")
if not any(a.values()): raise SystemExit("第一版應該要有洞，檢查器可能壞了")
