"""到期清單：照「最晚哪天動手」排序，挑出沒有人會處理的。今天是 2027-03-01。"""
import sys
from datetime import date, timedelta

from ch02.text import pad
from srelab.data import rows

NOW, LOOK = date(2027, 3, 1), 60
WEEK = "一二三四五六日"
# 從決定要換到全部換完，要幾天（本章假設）。平板要一台一台拿到手上，所以最長
LEAD = {"tls": 3, "client-cert": 10, "signing-key": 30, "api-key": 3, "domain": 5, "quota": 2, "license": 15, "app": 14, "payment-card": 10}


def start(r):
    """最晚哪天動手：到期日往前推需要的天數，落在週末就提早到週五。"""
    d = date.fromisoformat(r["expires"]) - timedelta(days=LEAD[r["kind"]])
    return d - timedelta(days=max(0, d.weekday() - 4))


def flags(r):
    out, d = [], date.fromisoformat(r["expires"])
    if not r["owner"]:
        out.append("沒有負責人")
    if "離職" in r["owner"]:
        out.append("負責人已離職")
    if r["auto_renew"] == "no":
        out.append("要人動手")
    if d.weekday() >= 5:
        out.append(f"那天是週{WEEK[d.weekday()]}")
    return out


if __name__ == "__main__":
    all_ = sorted(rows("expiry"), key=start)
    soon = [r for r in all_ if (date.fromisoformat(r["expires"]) - NOW).days <= LOOK]
    day = lambda d: f"{d:%m-%d}（{WEEK[d.weekday()]}）"
    print(f"[{NOW} 起 {LOOK} 天內到期] {len(soon)}/{len(all_)} 項，照「最晚哪天動手」排")
    print("  編號  最晚動手    到期        " + pad("什麼", 26) + pad("誰會受影響", 12) + "注意")
    for r in soon:
        print(f"  {r['id']}  {day(start(r))}  {day(date.fromisoformat(r['expires']))}  " + pad(r["name"], 26) + pad(r["used_by"], 12) + "、".join(flags(r)))
    nobody = [r["id"] for r in all_ if not r["owner"] or "離職" in r["owner"]]
    print(f"[沒有人會收到通知] {len(nobody)} 項：{'、'.join(nobody)}；其中 60 天內到期 {sum(r['id'] in nobody for r in soon)} 項")
    tls = [r["id"] for r in soon if r["kind"] == "tls"]
    print(f"[現有的「憑證剩 30 天就開票」（A-02）] 60 天內的 {len(soon)} 項裡，它看得到的種類只有 tls：{'、'.join(tls)}")
    who = {}
    for r in all_:
        for j in r["used_by"].split("、"):
            who.setdefault(j, []).append(r["id"])
    print("[同一件事靠幾個到期日] " + "；".join(f"{k} {len(v)} 個（{'、'.join(v)}）" for k, v in who.items() if len(v) > 1))
    odd = [r for r in all_ if r["kind"] == "tls" and r["last_renewed"] >= "2026-03-15" and (date.fromisoformat(r["expires"]) - date.fromisoformat(r["last_renewed"])).days > 200]
    for r in odd:
        print(f"[對不起來] {r['name']}：{r['last_renewed']} 換的，期限 {(date.fromisoformat(r['expires']) - date.fromisoformat(r['last_renewed'])).days} 天；那時候公開憑證最長只能 200 天")
    if not soon:
        sys.exit("沒有任何項目，先懷疑清單沒有讀到")
