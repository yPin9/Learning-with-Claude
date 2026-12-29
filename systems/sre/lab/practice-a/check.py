"""練習 A 的檢查器。用法：uv run python practice-a/check.py <資料夾>

資料夾裡要有 slo.json、1-onepage.md、2-organizer.md。通過回 0，有問題回 1，讀不到檔案回 2。
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ch05.try_targets import missed                                   # noqa: E402
from ch06.features import verdict                                     # noqa: E402
from ch06.policy import blocked, daily, grade, onsale_misses, problems  # noqa: E402
from ch07.chain import ceiling                                        # noqa: E402
from srelab.data import deps                                          # noqa: E402

# Ch 4 定下的規格：幾秒內算好、在哪裡量
SPEC = {"browse": (2, "cdn-log"), "checkout": (3, "edge-log"), "gate": (1, "tablet")}
FEATURES = {"活動頁倒數提醒": (["browse", "notify"], "2027-03-12"),
            "團體訂票": (["order", "seat", "payment"], "2027-03-19"),
            "主辦報表：票種分析": (["report"], "2027-03-26")}
ONSALE_PATH = {"order", "seat", "payment"}
EMPTY = {"", "TODO", "待定", "之後補", "?", "？"}
NUMBERS = {"target", "good_seconds", "used", "works", "window_days", "report_days", "list_days_before", "escalate_after_days"}
WORK = ("修", "完成", "驗證", "壓測", "上線")            # 結束條件裡至少要有一種「做完的事」


def pct(t):
    return f"{t * 100:g}%"


def day(s):
    try:
        return datetime.strptime(str(s), "%Y-%m-%d")
    except ValueError:
        return None


def shape(want, got, at=""):
    """拿參考的欄位形狀比對：缺的、空的、型別不對的都列出來。"""
    if isinstance(want, dict):
        if not isinstance(got, dict):
            return [f"{at} 應該是一組欄位"]
        return [x for k, v in want.items() for x in ([f"{at}{k} 沒有這個欄位"] if k not in got else shape(v, got[k], f"{at}{k}."))]
    if isinstance(want, list):
        if not isinstance(got, list) or (not got and not at.endswith("softened.")):
            return [f"{at[:-1]} 是空的"]
        kind = want[0] if want else None
        return [x for i, g in enumerate(got) for x in shape(kind, g, f"{at[:-1]}[{i}].")]
    name = at[:-1]
    if re.sub(r"\[\d+\]$", "", name).split(".")[-1] in NUMBERS:
        ok = isinstance(got, (int, float)) and not isinstance(got, bool)
        return [] if ok else [f"{name} 要填數字，現在是 {got!r}"]
    if isinstance(want, bool):
        return [] if isinstance(got, bool) else [f"{name} 要填 true 或 false"]
    return [f"{name} 還沒填"] if not isinstance(got, str) or got.strip() in EMPTY else []


TEXT, NUM = "字", 1
FORM = {
    "authors": [TEXT], "approvers": {"產品": TEXT, "工程": TEXT, "技術長": TEXT}, "approved_on": TEXT, "review_on": TEXT,
    "escalate_to": TEXT, "window_days": NUM,
    "journeys": [{"id": TEXT, "name": TEXT, "services": [TEXT], "valid": TEXT, "valid_excludes": [TEXT], "good": TEXT,
                  "good_seconds": NUM, "measured_at": TEXT, "paired": TEXT, "not_seen": TEXT, "target": NUM, "why": TEXT,
                  "softened": [{"dependency": TEXT, "how": TEXT, "works": NUM, "last_tested": TEXT, "owner": TEXT, "due": TEXT}]}],
    "onsale": {"name": TEXT, "target": NUM, "rule": TEXT, "list_owner": TEXT, "list_days_before": NUM, "services": [TEXT],
               "level": TEXT, "owner": TEXT, "interim": TEXT, "exit": TEXT, "escalate_after_days": NUM},
    "levels": [{"name": TEXT, "used": NUM, "owner": TEXT, "require": [TEXT], "do": TEXT, "exit": TEXT}],
    "never_block": [TEXT], "no_events": TEXT, "no_data": TEXT,
    "features": [{"name": TEXT, "decision": TEXT, "tell_by": TEXT}],
    "contract": {"target": NUM, "window": TEXT, "formula": TEXT, "exclude": TEXT, "report_days": NUM, "sign_after": TEXT},
}


def check_form(d):
    out = shape(FORM, d)
    if out:
        return out
    ids = [j["id"] for j in d["journeys"]]
    if sorted(ids) != sorted(SPEC):
        out.append(f"journeys 要剛好是 {'、'.join(SPEC)}，現在是 {'、'.join(ids)}")
    if sorted(f["name"] for f in d["features"]) != sorted(FEATURES):
        out.append("features 要剛好是品妍的三個功能")
    targets = [(j["name"], j["target"]) for j in d["journeys"]] + [("開賣", d["onsale"]["target"]), ("合約", d["contract"]["target"])]
    out += [f"{n}的目標要大於 0、小於 1，現在是 {t}（100% 沒有預算可以花）" for n, t in targets if not 0 < t < 1]
    dates = [("approved_on", d["approved_on"]), ("review_on", d["review_on"])] + [(f"{f['name']} 的 tell_by", f["tell_by"]) for f in d["features"]]
    out += [f"{n} 要寫成 YYYY-MM-DD，現在是 {v!r}" for n, v in dates if not day(v)]
    return out


def check_spec(d):
    out = []
    if d["window_days"] < 7 or d["window_days"] % 7:
        out.append(f"時間窗 {d['window_days']} 天不是七的倍數，每次包含的週末數會不同")
    for j in d["journeys"]:
        sec, where = SPEC[j["id"]]
        if j["good_seconds"] != sec:
            out.append(f"{j['name']}：Ch 4 的規格是 {sec} 秒，這裡寫 {j['good_seconds']}")
        if j["measured_at"] != where:
            out.append(f"{j['name']}：Ch 4 在 {where} 量，這裡是 {j['measured_at']}")
    by = {j["id"]: j for j in d["journeys"]}
    text = "".join(by["checkout"]["valid_excludes"])
    if "機器人" not in text or "卡" not in text:
        out.append("送出訂單的分母沒有說明怎麼處理機器人與卡片被拒")
    if "候位室" not in by["checkout"]["paired"]:
        out.append("送出訂單沒有搭配候位室放行比例：少放人進來，數字就會變漂亮")
    if "離線" not in by["gate"]["valid"]:
        out.append("入場驗票的分母沒有包含離線模式")
    return out


def check_deps(d, notes):
    out, D, until = [], deps(), day(d["review_on"])
    for j in d["journeys"]:
        soft = {}
        for s in j["softened"]:
            if s["dependency"] not in D["journeys"][j["id"]]:
                out.append(f"{j['name']}：清單裡沒有 {s['dependency']} 這個依賴")
            elif not 0 <= s["works"] <= 1:
                out.append(f"{j['name']}：{s['dependency']} 的退路接得住的比例要在 0 到 1 之間")
            elif not day(s["due"]) or day(s["due"]) > until:
                out.append(f"{j['name']}：{s['dependency']} 的退路要在下次檢視之前完成，現在是 {s['due']}")
            elif s["last_tested"] != "沒有測過" and not day(s["last_tested"]):
                out.append(f"{j['name']}：{s['dependency']} 的 last_tested 要寫日期，或寫「沒有測過」")
            else:
                soft[s["dependency"]] = s["works"]
        bare, best = ceiling(D, j["id"])[0], ceiling(D, j["id"], soft)[0]
        if j["target"] > best:
            out.append(f"{j['name']}：目標 {pct(j['target'])} 高於依賴撐得起的 {best:.2%}，要有退路或調低目標")
        elif j["target"] > bare:
            untested = [s["dependency"] for s in j["softened"] if s["last_tested"] == "沒有測過"]
            notes.append(f"{j['name']} {pct(j['target'])}：沒有退路是 {bare:.2%}，有退路 {best:.2%}" + (f"；沒有測過：{'、'.join(untested)}" if untested else ""))
    return out


def policy_of(d):
    return {**{k: d[k] for k in ("approvers", "review_on", "escalate_to", "window_days", "levels", "onsale", "never_block", "no_events", "no_data")},
            "objectives": d["journeys"]}


def check_policy(d):
    p, out = policy_of(d), []
    out += problems(p)
    used = [v["used"] for v in d["levels"]]
    if len(used) < 2 or used != sorted(set(used)) or used[-1] < 1:
        out.append("等級要由輕到重至少兩級，最後一級在預算用完（1.0）時觸發；只有一級等於到最後一刻才反應")
    if not all(0 < u for u in used):
        out.append("觸發比例要大於 0，否則每天都在觸發")
    for who, text in [(f"「{v['name']}」", v["exit"]) for v in d["levels"] if v["used"] >= 1] + [("開賣", d["onsale"]["exit"])]:
        if not any(w in text for w in WORK):
            out.append(f"{who}的結束條件沒有寫要做完什麼：{text!r}")
    for need in ("退版", "安全", "憑證"):
        if not any(need in x for x in d["never_block"]):
            out.append(f"例外清單沒有「{need}」，凍結時會擋住它")
    o = d["onsale"]
    if o["level"] not in [v["name"] for v in d["levels"]]:
        out.append(f"開賣沒達到時的等級 {o['level']!r} 不在 levels 裡")
    if set(o["services"]) != ONSALE_PATH:
        out.append(f"開賣沒達到時要停的是 order、seat、payment，現在是 {'、'.join(o['services'])}")
    if o["list_days_before"] < 7:
        out.append("開賣名單要在一週前確定，否則失敗的那場可以事後不算")
    if d["contract"]["target"] >= next(j["target"] for j in d["journeys"] if j["id"] == "checkout"):
        out.append("合約不比內部目標寬，沒有空間先發現、先處理")
    if "÷" not in d["contract"]["formula"] and "除以" not in d["contract"]["formula"]:
        out.append("合約沒有寫出算式，同一個月可以算出好幾個答案")
    return out


def check_replay(d, notes):
    p, out = policy_of(d), []
    if not all(w in d["onsale"]["rule"] for w in ("每", "場")) or "最多" in d["onsale"]["rule"]:
        out.append(f"開賣的規則 {d['onsale']['rule']!r}：去年倒了三場，它每一季都合格")
    if not any(t.day == 19 for t, _ in onsale_misses(p)):
        out.append("重放 2 月 19 日，開賣的規則沒有反應")
    for j in d["journeys"]:
        red = missed(j["id"], j["target"])
        if len(red) > 4:
            out.append(f"{j['name']}：去年有 {len(red)} 個月不及格，永遠紅的燈沒有人會看")
        if j["id"] == "gate" and len(red) < 3:
            out.append(f"入場驗票：去年三次大事故，這個目標只抓到 {len(red)} 個月")
        level = [lv for _, lv, _ in grade(p, j, daily(j))]
        stop = sum(lv == d["levels"][-1]["name"] for lv in level)
        if stop > 7:
            out.append(f"{j['name']}：二月有 {stop} 天停在「{d['levels'][-1]['name']}」，後面的四週也會是")
        if j["id"] == "browse" and all(lv == "正常" for lv in level[22:]):
            out.append("查活動：INC-26 圖片壞了 31 小時，政策完全沒有反應")
    notes.append(f"二月重放：115 筆變更會擋 {len(blocked(p))} 筆")
    return out


def check_features(d):
    p, out = policy_of(d), []
    need = {"正常": [], **{v["name"]: v["require"] for v in d["levels"]}}
    for f in d["features"]:
        services, promised = FEATURES[f["name"]]
        level, why = verdict(p, services)
        want = "等" if "nothing" in need[level] else "小量放行" if "canary" in need[level] else "上"
        if f["decision"] != want:
            out.append(f"{f['name']}：照你的政策（{why}：{level}）應該是「{want}」，這裡寫「{f['decision']}」")
        if day(f["tell_by"]) >= day(promised):
            out.append(f"{f['name']}：{f['tell_by']} 才告訴客戶，已經到答應的日期 {promised}")
    return out


def check_docs(d, one, org):
    out = []
    size = len(re.sub(r"\s", "", one))
    if not 200 <= size <= 600:
        out.append(f"1-onepage.md 有 {size} 字，要在 200 到 600 之間")
    for t in sorted({j["target"] for j in d["journeys"]} | {d["onsale"]["target"]}):
        if not re.search(rf"(?<![\d.]){re.escape(pct(t))}", one):
            out.append(f"1-onepage.md 沒有寫到目標 {pct(t)}，或和 slo.json 不一致")
    if "決定" not in one:
        out.append("1-onepage.md 沒有說要思妤決定什麼")
    if any(s["last_tested"] == "沒有測過" for j in d["journeys"] for s in j["softened"]) and not re.search(r"沒有?測過|還沒測|尚未測", one):
        out.append("1-onepage.md 沒有提到有退路還沒測過")
    size = len(re.sub(r"\s", "", org))
    if not 120 <= size <= 500:
        out.append(f"2-organizer.md 有 {size} 字，要在 120 到 500 之間")
    out += [f"2-organizer.md 用了內部的詞：{w}" for w in ("SLO", "SLI", "錯誤預算", "燃燒率", "凍結") if w in org]
    out += [f"2-organizer.md 提到個人：{w}" for w in ("冠宇", "立安", "佩珊", "詠晴") if w in org]
    for x in re.findall(r"\d+(?:\.\d+)?(?=%)", org):
        if float(x) > d["contract"]["target"] * 100 + 1e-9:
            out.append(f"2-organizer.md 寫了 {x}%，比合約提案的 {pct(d['contract']['target'])} 還高")
    if pct(d["contract"]["target"]) not in org or not re.search(r"÷|除以", org):
        out.append("2-organizer.md 沒有寫出提案的數字和算法")
    if not re.search(r"2 ?月 ?19 ?日", org):
        out.append("2-organizer.md 沒有提到 2 月 19 日")
    return out


def check(folder):
    """回傳 [(類別, 問題)] 與註記。表格沒填完就不往下算。"""
    folder = Path(folder)
    d = json.loads((folder / "slo.json").read_text(encoding="utf-8"))
    one, org = ((folder / n).read_text(encoding="utf-8") for n in ("1-onepage.md", "2-organizer.md"))
    notes = []
    form = check_form(d)
    if form:
        return [("表格", x) for x in form], notes
    found = []
    for name, got in (("規格", check_spec(d)), ("依賴", check_deps(d, notes)), ("政策", check_policy(d))):
        found += [(name, x) for x in got]
    if not problems(policy_of(d)):                     # 政策讀得懂，才有辦法重放
        found += [("重放", x) for x in check_replay(d, notes)] + [("功能", x) for x in check_features(d)]
    else:
        found.append(("重放", "政策還無法執行，沒有重放（不算通過）"))
    return found + [("文件", x) for x in check_docs(d, one, org)], notes


def main(folder):
    try:
        found, notes = check(folder)
    except (OSError, json.JSONDecodeError) as e:
        print(f"{folder}：讀不到，沒有檢查（{type(e).__name__}）")
        return 2
    print(f"{folder}：{'PASS' if not found else f'{len(found)} 個問題'}")
    show = 8 if found and found[0][0] == "表格" else len(found)      # 表格沒填完時不必全部列出來
    for kind, x in found[:show]:
        print(f"  [{kind}] {x}")
    if len(found) > show:
        print(f"  還有 {len(found) - show} 個；表格填完才會往下檢查")
    if not found:
        for x in notes:
            print("  · " + x)
    return 1 if found else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("用法：uv run python practice-a/check.py <資料夾>")
    sys.exit(main(sys.argv[1]))
