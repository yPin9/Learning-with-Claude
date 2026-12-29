"""生產就緒審查：讀 services/*.json，查證據、時效，並拿公司自己的資料核對自己填的答案。

用法：uv run python -m ch43.prr                       四個服務一起看
      uv run python -m ch43.prr ch43/services/gate.json [--today 2027-03-23] [--all]
結束碼（單一檔案）：0 可以上或有條件上／1 不能上，或還不知道／2 讀不到
"""
import json
import sys
from datetime import date
from pathlib import Path

from ch02.text import pad
from srelab.data import rows

TODAY = date(2027, 3, 23)
LAB = Path(__file__).resolve().parents[1]
LEVELS = ("簡版", "標準", "全套")
# 編號: (哪一級開始要答, 問題, 證據幾天內有效；None＝不要求日期, 誰看)。「資料」＝程式直接查公司資料，不採信自己填的
ITEMS = {
    "owner": (0, "上線後誰負責", None, "程式"),
    "notice": (0, "壞了誰會先知道，靠什麼", None, "人"),
    "rollback": (0, "怎麼退；上次真的退過是哪天", 180, "程式"),
    "absent": (0, "它不見的時候，使用者看到什麼", None, "人"),
    "toil": (0, "帶來哪些手動工作；客戶變三倍時誰做", None, "人"),
    "slo": (1, "SLI、目標、預算用完誰停", 365, "程式"),
    "fallback": (1, "每個依賴的退路；上次真的關掉是哪天", 180, "程式"),
    "timeouts": (1, "逾時、重試、隊伍上限", 180, "程式"),
    "runbook": (1, "手冊；沒寫的人上次照做是哪天", 90, "程式"),
    "expiry": (1, "會到期的東西", None, "資料"),
    "load": (2, "壓測到預期尖峰的 1.5 倍", 90, "程式"),
    "restore": (2, "資料還原過", None, "資料"),
    "onsale": (2, "開賣當下會搶到誰的資源", None, "人"),
    "rollout": (2, "分幾步放行，每步看什麼、多久", None, "人"),
    "oncall": (2, "值班的人演練過了", 180, "程式"),
    "stop": (2, "誰能喊停，不必再問人", None, "人"),
}
RISKS = {"money": "會動到錢", "journey": "在三條旅程的必經路上", "personal": "碰到個資", "irreversible": "做錯了收不回來", "peak": "尖峰時流量會暴衝"}


def level(svc):
    """五題風險：中兩題以上全套，中一題標準，都沒中簡版。沒答完就報錯，不能當成沒風險。"""
    if set(svc.get("risks", {})) != set(RISKS) or any(not isinstance(v, bool) for v in svc["risks"].values()):
        raise ValueError(f"{svc.get('name', '?')}：五題風險沒有答完")
    return min(2, sum(svc["risks"].values()))


def from_data(key, svc, today):
    """不問人，直接查。回傳 (狀態, 說明)。沒有登記要查什麼，算未知。"""
    if key == "expiry":
        names = svc.get("expiry_used_by")
        if names is None:
            return "未知", "沒有登記用到哪些會到期的東西"
        mine = [r for r in rows("expiry") if any(n in r["used_by"] for n in names)]
        if names and not mine:
            return "未知", "到期清單裡一項都對不到，名字可能寫錯"
        bad = []
        for r in mine:
            left = (date.fromisoformat(r["expires"]) - today).days
            if not r["owner"]:
                bad.append(f"{r['id']} 沒有負責人")
            elif r["auto_renew"] == "no" and left < 30:
                bad.append(f"{r['id']} 剩 {left} 天要手動換" if left >= 0 else f"{r['id']} 已經過期 {-left} 天")
        return ("不通過", "；".join(bad)) if bad else ("通過", f"查了 {len(mine)} 項；自動更新的只看清單，沒有真的去量")
    names = svc.get("datasets")
    if names is None:
        return "未知", "沒有登記寫到哪些資料"
    have = {r["dataset"]: r for r in rows("backups")}
    if set(names) - set(have):
        return "未知", f"備份清單裡沒有 {'、'.join(sorted(set(names) - set(have)))}"
    bad = [n for n in names if not have[n]["last_restore_test"]]
    return ("不通過", f"{'、'.join(bad)} 從來沒有還原過") if bad else ("通過", f"查了 {len(names)} 份")


def judge(key, svc, today):
    need, _, days, by = ITEMS[key]
    a = svc.get("answers", {}).get(key) or {}
    if by == "資料":
        state, why = from_data(key, svc, today)
        return state, why + ("（自己填的是「有」）" if state == "不通過" and a.get("answer") else "")
    if "na" in a:
        return ("不適用", a["na"]) if len(str(a["na"]).strip()) >= 8 else ("未知", "寫了不適用，沒有理由")
    if not str(a.get("answer", "")).strip():
        return "未知", "沒有填"
    if days is None:
        return "通過", a["answer"]
    try:
        when = date.fromisoformat(a.get("date", ""))
    except ValueError:
        return "未知", "沒有日期"
    f = LAB / a.get("evidence", "沒有寫")
    if not f.is_file() or a["date"] not in f.read_text(encoding="utf-8"):
        return "未知", f"證據對不上：{a.get('evidence', '沒有寫')}"
    if when > today:
        return "未知", f"{when} 還沒到，這是計畫，不是證據"
    if (today - when).days > days:
        return "過期", f"{(today - when).days} 天前，上限 {days} 天"
    return "通過", a["answer"]


def review(svc, today=TODAY):
    """回傳 (級別, {項目: (狀態, 說明)}, 結論)。"""
    lv = level(svc)
    res = {k: judge(k, svc, today) for k, v in ITEMS.items() if v[0] <= lv}
    waived = {}
    for w in svc.get("waivers", []):
        try:
            ok = date.fromisoformat(w["until"]) >= today and w["by"] != svc["answers"]["owner"]["answer"] and w["why"].strip()
        except (KeyError, ValueError):
            ok = False
        if ok:
            waived[w["item"]] = w
    left = {k: s for k, (s, _) in res.items() if s in ("未知", "不通過", "過期")}
    open_ = {k: s for k, s in left.items() if k not in waived or s == "未知"}       # 不知道的事不能簽名放行
    if any(s != "未知" for s in open_.values()):
        verdict = "不能上"
    elif open_:
        verdict = "還不知道"
    else:
        verdict = f"有條件上，到 {min(waived[k]['until'] for k in left)}" if left else "可以上"
    return lv, res, verdict


def count(res):
    return {s: sum(x == s for x, _ in res.values()) for s in ("通過", "不通過", "過期", "未知", "不適用")}


def show(svc, today, everything=False):
    lv, res, verdict = review(svc, today)
    print(f"[{svc['name']}] {LEVELS[lv]}，{len(res)} 題 → {verdict}")
    for k, (s, why) in res.items():
        if everything or s in ("未知", "不通過", "過期"):
            print(f"  {pad(s, 6)}  {ITEMS[k][1]}　← {why}")
    return verdict


def main(argv):
    today = date.fromisoformat(argv[argv.index("--today") + 1]) if "--today" in argv else TODAY
    files = [a for a in argv if a.endswith(".json")]
    if files:
        try:
            svc = json.loads((LAB / files[0]).read_text(encoding="utf-8"))
            verdict = show(svc, today, "--all" in argv)
        except (OSError, ValueError) as e:
            print(f"讀不到：{e}")
            return 2
        return 0 if verdict.startswith(("可以", "有條件")) else 1
    print(f"[四個服務，{today}]")
    print("  服務                    級別  題數  通過  不通過  過期  未知  不適用  結論")
    for f in ("report-types", "ai-chat", "group-order", "gate"):
        svc = json.loads((LAB / f"ch43/services/{f}.json").read_text(encoding="utf-8"))
        lv, res, verdict = review(svc, today)
        c = count(res)
        print(f"  {pad(svc['name'], 22)}  {LEVELS[lv]}  {len(res):4}  {c['通過']:4}  {c['不通過']:6}  {c['過期']:4}  {c['未知']:4}  {c['不適用']:6}  {verdict}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
