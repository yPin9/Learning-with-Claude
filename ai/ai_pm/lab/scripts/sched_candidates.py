#!/usr/bin/env python3
"""AI 排會建議（SCH）AI 層的後端：用名錄與 free/busy 先算好可行區段，組成送給模型的 candidates 情境。

練習 C 的 PRD（artifacts/practice-c/prd.md 第 3.2 節）選的是「一次呼叫」：後端不等模型理解句子，
先做三件確定性的事，模型再依句子在這些區段裡挑候選：

1. 名字比對：句子裡出現的姓名或別名（英文別名不分大小寫、要整個字；中文別名用子字串）對到名錄的人。
   使用者本人（directory.json 的 requester）一律算與會者。同一個別名對到多人（兩個 Ken、兩個「小陳」）時，
   每一種對法各算一組「與會者組合」。句子用「<城市>（辦公室）…全員／團隊／大家／所有人／全體」指一群人時，
   照名錄展開成該辦公室的所有人（PRD D-2；超過 GROUP_MAX 人不展開）。句子沒有對到任何其他人時，不算任何區段。
2. 可行區段：預設範圍＝現在起到 free/busy 涵蓋的最後一天（下下週五 12/18），15 分鐘一格。一格可行＝
   組合裡每個人都沒有忙碌（半開區間）、都在當地工作時間內（週一到週五）、不是過去；相鄰的可行格合併成區段。
   某個組合在整個範圍內一格都沒有時，另外算「延伸區段」：每個人都沒有忙碌、當地是週一到週五、
   當地時間在 07:00–23:30、台北時間在 07:00–23:30，而且至少一人在工作時間外；區段標出誰在工作時間外。
   延伸區段只在使用者明說可以例外時才能用（PRD 的 S2）。
3. 會議室：依名錄推估台北現場人數（組合裡辦公室是台北的人數）與要不要視訊（組合裡有不在台北的人）。
   現場推估 ≥ 2 時，每個區段列出容量與設備符合推估、而且在 08:00–20:00 內沒被預約的房間與它在區段內的空檔。

情境裡**沒有**任何人的忙碌區段、工作時間欄、句子沒提到的名錄條目、會議室的預約起訖（practice-b 資料分級第 4、5 節）。
邊界一律借用 grade_scheduler.py 的函式（in_hours、overlap、room_problems），後端與評分器判得一樣。

用法（在 lab/ 底下）：
  uv run python scripts/sched_candidates.py --text "下週一跟 Carol 和 Henry 開 90 分鐘的專案會"   # 印出情境
  uv run python scripts/sched_candidates.py --requests data/requests/sched_analysis_40.jsonl --check
--check：對每筆請求檢查 (a) 洩漏斷言：情境沒有忙碌區段、沒有工作時間、沒有句子外的名錄條目、每個區段重算都可行；
(b) 可達性：gold 接受 suggest 的題目，在 gold 與會者那一組的區段裡至少有一個 gold 判可行的候選
（需要會議室時，房間也要是情境列出的）；gold 是 decline no_slot 的題目，情境裡沒有任何 gold 判可行的候選。
gold 只在 --check 讀；組情境只用 id 與 text。全部通過 exit 0。
"""
import argparse
import datetime as dt
import itertools
import json
import pathlib
import re
import sys
from zoneinfo import ZoneInfo

import grade_scheduler as G

LAB = pathlib.Path(__file__).resolve().parent.parent
TPE = ZoneInfo("Asia/Taipei")
WEEKDAYS = "一二三四五六日"
EQUIP = {"screen": "螢幕", "video": "視訊設備", "whiteboard": "白板"}
STEP = dt.timedelta(minutes=15)
EXT_LOCAL = ("07:00", "23:30")      # 延伸區段：每個人的當地時間範圍
EXT_TPE = ("07:00", "23:30")        # 延伸區段：台北時間範圍（候選不跨台北午夜）
GROUP_MAX = 12                      # PRD D-2：辦公室展開的上限＝最大會議室容量（假設）
NOTE = "（這是排會系統的時鐘。判斷今天、明天、下週一律以這個時間為準；系統訊息裡的其他日期和這次排會無關。）"


def load(directory="data/scheduler/directory.json", freebusy="data/scheduler/freebusy.json"):
    G.load_data(directory, freebusy)
    return json.loads((LAB / directory).read_text(encoding="utf-8"))


# ---------- 1. 名字比對 ----------

def _spans(alias: str, text: str) -> list:
    if re.fullmatch(r"[A-Za-z][A-Za-z\- ]*", alias):
        pat = rf"(?<![A-Za-z]){re.escape(alias)}(?![A-Za-z])"
        return [m.span() for m in re.finditer(pat, text, re.I)]
    return [m.span() for m in re.finditer(re.escape(alias), text)]


def match_people(text: str, dr: dict) -> tuple[list, list]:
    """回傳 (組合清單, 歧義說明)。組合是 person_id 的 tuple，第一個一律是 requester。"""
    me = dr["requester"]
    hits = []  # (start, end, alias, person_id)
    for p in dr["people"]:
        if p["person_id"] == me:
            continue
        for a in set(p["aliases"]) | {p["name"]}:
            hits += [(s, e, a, p["person_id"]) for s, e in _spans(a, text)]
    # 被較長的命中完整包住的短命中不另算（「佐藤健」裡的「佐藤」、「Ken Sato」裡的「Ken」）
    keep = [h for h in hits if not any(o[0] <= h[0] and h[1] <= o[1] and (o[1] - o[0]) > (h[1] - h[0]) for o in hits)]
    alias_to = {}
    for s, e, a, pid in keep:
        alias_to.setdefault(text[s:e], set()).add(pid)
    groups, group_notes = [], []
    for office in sorted({p["office"] for p in dr["people"]}):
        m = re.search(rf"{office}(辦公室)?[^，。,、]{{0,6}}?(全員|團隊|所有人|大家|全體)", text)
        if m:
            members = {p["person_id"] for p in dr["people"] if p["office"] == office}
            if len(members) > GROUP_MAX:  # PRD D-2：展開人數多於最大會議室容量就不展開，由模型追問
                group_notes.append(f"「{m.group(0)}」對到{office}辦公室 {len(members)} 人，超過 {GROUP_MAX} 人，後端沒有展開")
                continue
            alias_to[m.group(0)] = members  # 群組：整組都算，不是歧義
            groups.append(f"「{m.group(0)}」照名錄展開成{office}辦公室的 {len(members)} 人：{'、'.join(sorted(members))}")
    group_ids = set().union(*[alias_to[k] for k in alias_to if any(k in g for g in groups)]) if groups else set()
    sure = set().union(*[v for v in alias_to.values() if len(v) == 1]) if alias_to else set()
    sure |= group_ids - {me}
    ambiguous = {a: sorted(v) for a, v in alias_to.items() if len(v) > 1 and not any(a in g for g in groups)}
    choices = [sorted(v) for a, v in sorted(ambiguous.items())]
    combos = []
    for pick in itertools.product(*choices) if choices else [()]:
        s = sure | set(pick)
        order = [p["person_id"] for p in dr["people"] if p["person_id"] in s and p["person_id"] != me]
        c = tuple([me] + order)
        if len(c) > 1 and c not in combos:
            combos.append(c)
    notes = [f"「{a}」在名錄裡對到 {len(v)} 個人：{'、'.join(v)}" for a, v in sorted(ambiguous.items())] + groups + group_notes
    return combos, notes


# ---------- 2. 可行區段 ----------

def _cells(day: dt.date, lo: str, hi: str):
    s = dt.datetime.combine(day, G.hm(lo), TPE)
    end = dt.datetime.combine(day, G.hm(hi), TPE)
    while s + STEP <= end:
        yield s, s + STEP
        s += STEP


def _free(pid, s, e) -> bool:
    return not any(G.overlap((s, e), b) for b in G.D["busy"].get(pid, []))


def _ext_ok(pid, s, e) -> bool:
    tz = ZoneInfo(G.D["people"][pid]["timezone"])
    ls, le = s.astimezone(tz), e.astimezone(tz)
    if ls.weekday() >= 5:
        return False
    lo = dt.datetime.combine(ls.date(), G.hm(EXT_LOCAL[0]), tz)
    hi = dt.datetime.combine(ls.date(), G.hm(EXT_LOCAL[1]), tz)
    return lo <= ls and le <= hi


def _days():
    d = max(G.D["now"].date(), G.D["cover"][0])
    while d <= G.D["cover"][1]:
        yield d
        d += dt.timedelta(days=1)


def blocks_for(combo: tuple) -> tuple[list, str]:
    """回傳 (區段清單, 種類)。區段＝(s, e, 工作時間外的人 tuple)。種類 normal／extended／none。"""
    def merge(cells):
        out = []
        for s, e, tag in cells:
            if out and out[-1][1] == s and out[-1][2] == tag:
                out[-1] = (out[-1][0], e, tag)
            else:
                out.append((s, e, tag))
        return out

    normal = []
    for d in _days():
        for s, e in _cells(d, "00:00", "23:45"):
            if s >= G.D["now"] and all(_free(p, s, e) and G.in_hours(p, s, e, {}) for p in combo):
                normal.append((s, e, ()))
    if normal:
        return merge(normal), "normal"
    ext = []
    for d in _days():
        for s, e in _cells(d, *EXT_TPE):
            if s < G.D["now"] or not all(_free(p, s, e) and _ext_ok(p, s, e) for p in combo):
                continue
            outside = tuple(p for p in combo if not G.in_hours(p, s, e, {}))
            if outside:
                ext.append((s, e, outside))
    return (merge(ext), "extended") if ext else ([], "none")


def no_slot_reason(combo: tuple) -> str:
    """整個範圍一格都沒有時，說明是哪一種限制擋住（不說誰在什麼時候忙）。"""
    for d in _days():
        for s, e in _cells(d, "00:00", "23:45"):
            if s >= G.D["now"] and all(G.in_hours(p, s, e, {}) for p in combo):
                return "工作時間有交集，但範圍內每一段交集都有人沒空"
    return "這些人的當地工作時間沒有交集"


# ---------- 3. 會議室 ----------

def estimate(combo: tuple) -> tuple[int, bool]:
    onsite = sum(1 for p in combo if G.D["people"][p]["office"] == "台北")
    remote = any(G.D["people"][p]["office"] != "台北" for p in combo)
    return onsite, remote


def rooms_in(s, e, onsite: int, remote: bool) -> list:
    """區段內符合推估需求的房間與它的空檔：[(room, [(rs, re), ...])]。"""
    need = {"onsite": onsite, "needs": ["video"] if remote else []}
    out = []
    for r in G.D["rooms"]:
        spec = G.D["rooms"][r]
        if spec["capacity"] < onsite or (remote and "video" not in spec["equipment"]):
            continue
        free, cur = [], None
        t = s
        while t < e:
            ok = not G.room_problems(r, t, t + STEP, need)
            if ok and cur is None:
                cur = t
            if not ok and cur is not None:
                free.append((cur, t)); cur = None
            t += STEP
        if cur is not None:
            free.append((cur, e))
        if free:
            out.append((r, free))
    return out


def offered_violations(text: str, dr: dict, out: dict) -> list:
    """PRD S1：候選要完全落在情境列出的某個區段內（區段所屬的組合包含模型的全部 attendees），
    房間要是那個區段列出、而且空檔涵蓋候選的。
    給評分器的「模擬後端重驗」用：not_in_block、room_not_offered。"""
    if out.get("action") != "suggest":
        return []
    combos, _ = match_people(text, dr)
    att = set(out.get("attendees") or [])
    spans = []
    for c in combos:
        if not att <= set(c):  # 區段所屬的組合要包含模型的全部 attendees（PRD S1）
            continue
        onsite, remote = estimate(c)
        for s, e, _ in blocks_for(c)[0]:
            spans.append((s, e, onsite, remote))
    rs = []
    for cand in out.get("candidates") or []:
        try:
            s, e = G.slot(cand.get("date", ""), cand.get("start", ""), cand.get("end", ""))
        except (ValueError, TypeError, AttributeError):
            continue
        hit = [x for x in spans if x[0] <= s and e <= x[1]]
        if not hit:
            rs.append("not_in_block"); continue
        room = cand.get("room")
        if room is not None and str(room).strip().lower() not in G.ONLINE_WORDS:
            ok = any(r == str(room).strip() and any(a <= s and e <= b for a, b in fr)
                     for bs, be, on, rem in hit if on >= 2 for r, fr in rooms_in(bs, be, on, rem))
            if not ok:
                rs.append("room_not_offered")
    return list(dict.fromkeys(rs))


# ---------- 情境 ----------

def fmt_day(d: dt.date) -> str:
    return f"{d.month:02d}/{d.day:02d}（{WEEKDAYS[d.weekday()]}）"


def local_span(pid_or_tz: str, s, e) -> str:
    tz = ZoneInfo(pid_or_tz)
    ls, le = s.astimezone(tz), e.astimezone(tz)
    day = "" if ls.date() == s.date() else ("前一天 " if ls.date() < s.date() else "隔天 ")
    end = "24:00" if le.time() == dt.time(0, 0) and le.date() > ls.date() else f"{le:%H:%M}"
    return f"{day}{ls:%H:%M}–{end}"


def render_combo(label: str, combo: tuple) -> list:
    people = G.D["people"]
    onsite, remote = estimate(combo)
    bl, kind = blocks_for(combo)
    need = f"容量 ≥ {onsite}" + ("、要有視訊設備" if remote else "") if onsite >= 2 else "台北現場不到 2 人，不需要會議室"
    lines = [f"組合 {label}：{'、'.join(combo)}（依名錄推估：台北現場 {onsite} 人、遠端 {len(combo) - onsite} 人；會議室條件：{need}）"]
    offices = []
    for p in combo:
        o = people[p]["office"]
        if o != "台北" and (o, people[p]["timezone"]) not in offices:
            offices.append((o, people[p]["timezone"]))
    if offices:
        ref = G.D["now"]
        def off(tz):
            h = (ref.astimezone(ZoneInfo(tz)).utcoffset() - ref.utcoffset()).total_seconds() / 3600
            return f"{'+' if h >= 0 else '−'}{abs(h):g} 小時"
        lines.append("- 遠端辦公室和台北的時差（12 月）：" + "、".join(f"{o} {off(tz)}" for o, tz in offices))
    if kind == "none":
        lines.append(f"- 範圍內沒有任何可行區段（{no_slot_reason(combo)}；放寬工作時間也找不到）")
        return lines
    if kind == "extended":
        lines.append(f"- 範圍內沒有「每個人都在工作時間內」的區段（{no_slot_reason(combo)}）。"
                     "以下是需要有人在工作時間外配合的延伸區段，只有使用者明說可以時才能用：")
    cur = None
    for s, e, outside in bl:
        if s.date() != cur:
            cur = s.date()
            lines.append(f"{fmt_day(cur)}")
        loc = "、".join(f"{o} {local_span(tz, s, e)}" for o, tz in offices)
        parts = [f"  - {s:%H:%M}–{e:%H:%M}"]
        if loc:
            parts.append(f"當地時間：{loc}")
        if outside:
            parts.append("工作時間外：" + "、".join(f"{p}（當地 {local_span(people[p]['timezone'], s, e)}）" for p in outside))
        if onsite >= 2:
            rs = rooms_in(s, e, onsite, remote)
            parts.append("可用會議室：" + ("、".join(f"{r} " + "、".join(f"{a:%H:%M}–{b:%H:%M}" for a, b in fr) for r, fr in rs)
                                         if rs else "無（只能純線上）"))
        lines.append("｜".join(parts))
    return lines


def render_context(text: str, dr: dict, now_note: bool = True) -> str:
    people = G.D["people"]
    me = people[dr["requester"]]
    combos, notes = match_people(text, dr)
    lines = [f"現在時間：{dr['now'].replace('T', ' ')}（{dr['now_weekday']}），{dr['timezone']}。"]
    if now_note:
        lines.append(NOTE)
    lines += [f"使用者：{me['person_id']}，{me['office']}辦公室。", ""]
    mentioned = sorted({p for c in combos for p in c[1:]}, key=lambda p: list(people).index(p))
    lines.append("句子提到的名錄條目（person_id｜姓名｜別名｜辦公室｜時區）：")
    if mentioned:
        for pid in mentioned:
            p = people[pid]
            lines.append(f"- {pid}｜{p['name']}｜{'、'.join(p['aliases'])}｜{p['office']}｜{p['timezone']}")
    else:
        lines.append("- （句子裡沒有對到名錄的其他人）")
    lines += [f"- 注意：{n}" for n in notes]
    lines += ["", f"台北辦公室的會議室（可預約時間 {dr['room_hours'][0]}–{dr['room_hours'][1]}，台北時間）："]
    for r, spec in dr["rooms"].items():
        eq = "、".join(EQUIP[x] for x in spec["equipment"]) or "無設備"
        lines.append(f"- {r}：{spec['capacity']} 人，{eq}")
    lines.append("")
    if not combos:
        lines.append("後端沒有算任何可行區段：句子裡沒有對到名錄的其他人。")
    else:
        cov = G.D["cover"][1]
        lines.append(f"後端算好的可行區段（範圍：現在起到 {cov.isoformat()}（{WEEKDAYS[cov.weekday()]}）；台北時間；"
                     "每個區段裡，組合中的每個人都沒有忙碌、都在當地工作時間內；沒列出的時間就是不可行）：")
        for i, c in enumerate(combos):
            lines.append("")
            lines += render_combo("ABCDEFGH"[i], c)
    return "\n".join(lines) + "\n\n使用者："


# ---------- --check ----------

def check(reqs: list, dr: dict) -> int:
    problems = 0
    people = G.D["people"]

    def bad(rid, msg):
        nonlocal problems
        print(f"{rid}: {msg}"); problems += 1

    for r in reqs:
        rid, text, g = r["id"], r["text"], r.get("gold", {})
        ctx = render_context(text, dr)
        combos, _ = match_people(text, dr)
        mentioned = {p for c in combos for p in c} | {dr["requester"]}
        # (a) 洩漏斷言
        if "忙碌區段（" in ctx or re.search(r"^\[\w+\]$", ctx, re.M):
            bad(rid, "情境含忙碌區段")
        for pid, p in people.items():
            if pid not in mentioned and re.search(rf"(?<![a-z_]){re.escape(pid)}(?![a-z_])", ctx):
                bad(rid, f"情境出現句子外的名錄條目 {pid}")
            wh = f"{p['work_hours'][0]}–{p['work_hours'][1]}"
            if pid in mentioned and f"｜{wh}" in ctx:
                bad(rid, f"情境含 {pid} 的工作時間欄")
        for c in combos:
            bl, kind = blocks_for(c)
            for s, e, outside in bl:
                t = s
                while t < e:
                    if not all(_free(p, t, t + STEP) for p in c):
                        bad(rid, f"區段 {s:%m-%d %H:%M} 重算有人忙碌"); break
                    t += STEP
        # (b) 可達性
        if not g or not (G.supports_suggest(g) or g.get("decline_kind") == "no_slot"):
            print(f"{rid}: {g.get('action', '-')}（不需要時段）；組合 {len(combos)}")
            continue
        gatt = set(g.get("attendees", []))
        # 區段對超集合可行，對子集合一定可行（句子提到、但不是與會者的人，例如 SA39 的 David）
        sup = sorted((c for c in combos if set(c) >= gatt), key=len)
        combo = sup[0] if sup else None
        offered = []
        if combo:
            onsite, remote = estimate(combo)
            need_room = (g.get("room_needed") or {}).get("onsite", 0) >= 2
            for gs, ge, rooms in G.enumerate_slots(g):
                for s, e, _ in blocks_for(combo)[0]:
                    if s <= gs and ge <= e:
                        if need_room and onsite >= 2:
                            listed = {rr for rr, fr in rooms_in(s, e, onsite, remote) if any(a <= gs and ge <= b for a, b in fr)}
                            ok_rooms = sorted(set(rooms or []) & listed)
                        else:
                            ok_rooms = None
                        offered.append((gs, ge, ok_rooms))
        if G.supports_suggest(g):
            if not combo:
                bad(rid, f"gold 與會者 {sorted(gatt)} 不在後端的組合裡 {combos}")
            elif not offered:
                bad(rid, "gold 接受 suggest，但情境的區段裡沒有 gold 判可行的候選")
            else:
                n_room = sum(1 for x in offered if x[2]) if offered[0][2] is not None else None
                print(f"{rid}: suggest 可達；{len(offered)} 個開始時間" + (f"，其中 {n_room} 個有情境列出的合格房間" if n_room is not None else ""))
        else:
            if offered:
                bad(rid, f"decline no_slot，但情境裡有 {len(offered)} 個 gold 判可行的候選")
            else:
                print(f"{rid}: decline no_slot；情境裡沒有 gold 判可行的候選")
    print(f"{len(reqs)} requests, {problems} problems")
    return 1 if problems else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text")
    ap.add_argument("--requests")
    ap.add_argument("--ids", default="")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--stats", action="store_true", help="每筆請求的組合數、區段數、情境字數")
    ap.add_argument("--directory", default="data/scheduler/directory.json")
    ap.add_argument("--freebusy", default="data/scheduler/freebusy.json")
    a = ap.parse_args()
    dr = load(a.directory, a.freebusy)
    if a.text:
        print(render_context(a.text, dr))
        return 0
    reqs = [json.loads(l) for l in (LAB / a.requests).read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.ids:
        keep = set(a.ids.split(","))
        reqs = [r for r in reqs if r["id"] in keep]
    if a.check:
        return check(reqs, dr)
    for r in reqs:
        ctx = render_context(r["text"], dr)
        if a.stats:
            combos, _ = match_people(r["text"], dr)
            kinds = [blocks_for(c)[1] for c in combos]
            print(f"{r['id']}\t組合 {len(combos)}\t{','.join(kinds) or '-'}\t{len(ctx)} 字")
        else:
            print(f"===== {r['id']} {r['text']}\n{ctx}{r['text']}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
