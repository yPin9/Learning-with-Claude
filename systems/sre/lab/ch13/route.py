"""告警響了之後，到手機震動之前：靜音、抑制、分組。概念照 Prometheus 的 Alertmanager，這裡是簡化的模型。"""
from datetime import datetime, timedelta

D = lambda s: datetime.strptime("2027-" + s, "%Y-%m-%d %H:%M")
# (時間, 規則, 旅程, 級別)：Ch 12 的規則重放 2/19 中午
NOON = [(D("02-19 12:02"), "下單 快", "checkout", "page"), (D("02-19 12:02"), "下單 中", "checkout", "page"),
        (D("02-19 12:02"), "下單 慢", "checkout", "ticket"), (D("02-19 12:08"), "查活動 中", "browse", "page"),
        (D("02-19 12:13"), "查活動 快", "browse", "page"), (D("02-19 12:16"), "查活動 慢", "browse", "ticket")]
MAX_SILENCE = timedelta(days=1)


def bad_silence(s):
    """靜音單不合格的理由。"""
    out = [f"沒有寫{zh}" for k, zh in (("until", "到期時間"), ("by", "是誰設的"), ("why", "為什麼")) if not s.get(k)]
    if s.get("until") and s["until"] - s["since"] > MAX_SILENCE:
        out.append(f"超過 {MAX_SILENCE.days} 天")
    if not s.get("rule"):
        out.append("沒有指定規則，會蓋住整條旅程")
    return out


def silenced(alert, silences):
    t, rule, journey, _ = alert
    return any(s["since"] <= t < (s.get("until") or datetime.max) and s.get("rule") in (None, rule) and s["journey"] == journey for s in silences)


def deliver(alerts, silences=(), inhibit=True, group=True):
    """回傳 (讓手機響的, 併進同一則更新的, 被壓下的)。"""
    ring, update, muted, opened = [], [], [], {}
    for a in sorted(alerts, key=lambda a: a[0]):
        t, rule, journey, sev = a
        if silenced(a, silences):
            muted.append((a, "靜音"))
        elif inhibit and any(j == journey and s == "page" for _, _, j, s in ring + update):
            muted.append((a, "同一條旅程已經叫過人"))
        elif sev == "ticket":
            muted.append((a, "開票，不叫人"))
        elif group and opened and t - max(opened.values()) < timedelta(hours=1):
            opened[journey] = t
            update.append(a)
        else:
            opened[journey] = t
            ring.append(a)
    return ring, update, muted


def show(name, got):
    ring, update, muted = got
    print(f"  {name}：手機響 {len(ring)} 次，更新 {len(update)} 次，壓下 {len(muted)} 則")
    for a in ring:
        print(f"    響　　{a[0]:%H:%M}　{a[1]}")
    for a in update:
        print(f"    更新　{a[0]:%H:%M}　{a[1]}（加進同一則，不再響）")


def main():
    print("[2/19 中午，新規則產生的六則通知]")
    show("什麼都不做", deliver(NOON, inhibit=False, group=False))
    show("抑制＋分組", deliver(NOON))
    since = D("02-18 22:00")
    ok = {"since": since, "until": since + timedelta(hours=2), "by": "詠晴", "why": "壓測", "journey": "checkout", "rule": "下單 快"}
    lazy = {"since": since, "until": None, "by": "", "why": "壓測", "journey": "checkout", "rule": None}
    print("[前一晚 22:00 有人為了壓測設了靜音]")
    for name, s in (("指定規則、兩小時到期", ok), ("整條旅程、沒有期限", lazy)):
        ring, update, _ = deliver(NOON, [s])
        first = min((a[0] for a in ring + update), default=None)
        print(f"  {name}：隔天中午第一次響在 {first:%H:%M}，內容是「{ring[0][1]}」")
        print(f"    檢查：{'；'.join(bad_silence(s)) or '合格'}")


if __name__ == "__main__":
    main()
