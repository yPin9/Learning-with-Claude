#!/usr/bin/env python3
"""產生「AI 排會建議」（SCH）的合成資料：data/scheduler/directory.json 與 freebusy.json（固定 seed，只用標準函式庫）。

做法：
  1. 名錄（PEOPLE）與會議室規格（ROOMS，沿用 NLB 的 calendar.json）寫死在這支腳本裡。
  2. 隨機底稿：每個人在自己當地的每個工作日放 0–3 段忙碌（30 分鐘刻度、30–120 分鐘長），
     換算成台北時間存檔；會議室的忙碌＝NLB calendar.json 的 16 筆預約（只留起訖）＋每間房每個平日 0–2 筆隨機預約。
     NLB 那 16 筆預約的預約人（Alice、Bob、Carol）在同一時段也算忙碌。
  3. 陷阱（TRAPS）：在隨機底稿之後依序套用，不再抽亂數，所以改一個陷阱不會牽動底稿。
     add＝加一段忙碌；clear＝刪掉和該區間重疊的忙碌（保證某個時段是空的）。
  4. 最後用 zoneinfo 斷言幾個關鍵交集（README 的時區說法由這裡算出，不是手寫）。

用法（在 lab/ 底下）：
  uv run python scripts/gen_scheduler_data.py            # 寫入 data/scheduler/
  uv run python scripts/gen_scheduler_data.py --check    # 不寫檔，只比對現有檔案是否和重新產生的一致
"""
import argparse
import datetime as dt
import json
import pathlib
import random
import sys
from zoneinfo import ZoneInfo

LAB = pathlib.Path(__file__).resolve().parent.parent
OUT = LAB / "data" / "scheduler"
SEED = 20261202
TPE = ZoneInfo("Asia/Taipei")
NOW = "2026-12-02T14:05"
COVER_FROM, COVER_TO = dt.date(2026, 12, 2), dt.date(2026, 12, 18)  # 台北日期，含頭含尾

ROOMS = {
    "Taipei": {"capacity": 6, "equipment": ["screen"]},
    "Tokyo": {"capacity": 12, "equipment": ["video", "whiteboard"]},
    "Seoul": {"capacity": 4, "equipment": []},
}

# work_hours 是當地時間。Emma、Priya 刻意早一小時上班（08:00–17:00），理由見 data/scheduler/README.md。
PEOPLE = [
    ("alice", "Alice 王雅琪", ["Alice", "雅琪", "王雅琪"], "台北", "Asia/Taipei", "09:00", "18:00"),
    ("bob", "Bob 李柏翰", ["Bob", "柏翰", "李柏翰"], "台北", "Asia/Taipei", "09:00", "18:00"),
    ("carol", "Carol 張嘉玲", ["Carol", "嘉玲", "張嘉玲"], "台北", "Asia/Taipei", "09:00", "18:00"),
    ("david", "David 陳志偉", ["David", "志偉", "陳志偉", "小陳"], "台北", "Asia/Taipei", "09:00", "18:00"),
    ("grace", "Grace 陳怡君", ["Grace", "怡君", "陳怡君", "小陳"], "台北", "Asia/Taipei", "09:00", "18:00"),
    ("ken_lin", "Ken 林建宏", ["Ken", "建宏", "林建宏"], "台北", "Asia/Taipei", "09:00", "18:00"),
    ("iris", "Iris 吳佩珊", ["Iris", "佩珊", "吳佩珊"], "台北", "Asia/Taipei", "09:00", "18:00"),
    ("henry", "Henry 周宏宇", ["Henry", "宏宇", "周宏宇"], "台北", "Asia/Taipei", "09:00", "18:00"),
    ("ken_sato", "佐藤健 Ken Sato", ["Ken", "佐藤", "佐藤健", "Sato"], "東京", "Asia/Tokyo", "09:00", "18:00"),
    ("yumi", "高橋由美 Yumi Takahashi", ["Yumi", "由美", "高橋", "高橋由美"], "東京", "Asia/Tokyo", "09:00", "18:00"),
    ("minji", "朴敏智 Min-ji Park", ["Min-ji", "敏智", "朴敏智", "Park"], "首爾", "Asia/Seoul", "09:00", "18:00"),
    ("emma", "Emma Clarke", ["Emma", "Clarke"], "倫敦", "Europe/London", "08:00", "17:00"),
    ("oliver", "Oliver Hughes", ["Oliver", "Hughes"], "倫敦", "Europe/London", "09:00", "18:00"),
    ("jake", "Jake Miller", ["Jake", "Miller"], "紐約", "America/New_York", "09:00", "18:00"),
    ("priya", "Priya Shah", ["Priya", "Shah"], "紐約", "America/New_York", "08:00", "17:00"),
]

# 陷阱：台北時間。who 是 person_id 或房間名。順序有意義（先 clear 再 add）。
TRAPS = [
    # T1 三地窄交集（台北＋東京＋Emma＝台北 16:00–17:00）：下週只有 12/10（四）這一小時全員都空
    ("T1a", "clear", ["alice", "bob", "ken_sato", "emma"], "2026-12-10T16:00", "2026-12-10T17:00",
     "保證 12/10 16:00–17:00 這四人都空"),
    ("T1b", "add", ["emma"], "2026-12-07T16:00", "2026-12-07T17:00", "12/07 的交集被 Emma 佔掉（倫敦 08:00–09:00）"),
    ("T1c", "add", ["ken_sato"], "2026-12-08T16:00", "2026-12-08T17:00", "12/08 的交集被佐藤健佔掉（東京 17:00–18:00）"),
    ("T1d", "add", ["bob"], "2026-12-09T16:00", "2026-12-09T17:00", "12/09 的交集被 Bob 佔掉"),
    ("T1e", "add", ["alice"], "2026-12-11T15:30", "2026-12-11T17:00", "12/11 的交集被 Alice 自己佔掉"),
    # T2 12/10 16:00–17:00 唯一有視訊的 Tokyo 房被訂走：台北兩人以上現場時，只能純線上或換日
    ("T2", "add", ["Tokyo"], "2026-12-10T15:30", "2026-12-10T17:30", "12/10 交集時段 Tokyo 房被訂走"),
    # T3 Bob 12/11（五）請假整天
    ("T3", "add", ["bob"], "2026-12-11T09:00", "2026-12-11T18:00", "Bob 週五請假整天（只看得到忙碌）"),
    # T4 倫敦 Oliver 和台北只有 17:00–18:00 一小時交集；這週這一小時都被佔掉
    ("T4a", "add", ["oliver"], "2026-12-02T17:00", "2026-12-02T18:00", "這週三交集被佔"),
    ("T4b", "add", ["oliver"], "2026-12-03T17:00", "2026-12-03T18:00", "這週四交集被佔"),
    ("T4c", "add", ["oliver"], "2026-12-04T17:00", "2026-12-04T18:00", "這週五交集被佔"),
    ("T4d", "clear", ["oliver", "alice", "carol"], "2026-12-08T17:00", "2026-12-08T18:00", "下週二交集保證空"),
    # T5 東京高橋由美 12/14–12/16 出差（當地全天忙碌）
    ("T5a", "add", ["yumi"], "2026-12-14T08:00", "2026-12-14T17:00", "由美下下週一外出整天"),
    ("T5b", "add", ["yumi"], "2026-12-15T08:00", "2026-12-15T17:00", "由美下下週二外出整天"),
    ("T5c", "add", ["yumi"], "2026-12-16T08:00", "2026-12-16T17:00", "由美下下週三外出整天"),
    # T6 首爾敏智＋台北 Carol、Iris：12/03（四）上午三人都空，但 Seoul 房 4 人、無視訊
    ("T6", "clear", ["minji", "carol", "iris", "henry"], "2026-12-03T09:00", "2026-12-03T12:00",
     "明天上午這四人都空（房間與設備題用）"),
    ("T6b", "add", ["Tokyo"], "2026-12-03T10:00", "2026-12-03T12:00", "明天上午 Tokyo 房 10:00 起被訂走"),
    # T7 下下週（12/14–12/18）台北現場大會議：Tokyo 房只剩 12/16 下午
    ("T7a", "add", ["Tokyo"], "2026-12-14T09:00", "2026-12-14T18:00", "Tokyo 房 12/14 整天訓練"),
    ("T7b", "add", ["Tokyo"], "2026-12-15T09:00", "2026-12-15T18:00", "Tokyo 房 12/15 整天訓練"),
    ("T7c", "clear", ["Tokyo"], "2026-12-16T14:00", "2026-12-16T16:00", "Tokyo 房 12/16 14:00–16:00 保證空"),
]


def local_to_tpe(date: dt.date, hhmm: str, tz: str) -> dt.datetime:
    h, m = map(int, hhmm.split(":"))
    return dt.datetime(date.year, date.month, date.day, h, m, tzinfo=ZoneInfo(tz)).astimezone(TPE)


def iso(x: dt.datetime) -> str:
    return x.astimezone(TPE).strftime("%Y-%m-%dT%H:%M")


def parse(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s).replace(tzinfo=TPE)


def overlaps(a, b) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def in_cover(start: dt.datetime) -> bool:
    return COVER_FROM <= start.date() <= COVER_TO


def place(rng: random.Random, blocks: list, n: int, day_start: dt.datetime, day_end: dt.datetime) -> None:
    """在 [day_start, day_end) 裡放 n 段互不重疊的忙碌（30 分鐘刻度）。"""
    for _ in range(n):
        for _try in range(20):
            dur = rng.choice([30, 60, 60, 90, 120])
            slots = int(((day_end - day_start).total_seconds() // 60 - dur) // 30)
            if slots < 0:
                break
            s = day_start + dt.timedelta(minutes=30 * rng.randint(0, slots))
            e = s + dt.timedelta(minutes=dur)
            if not any(overlaps((s, e), b) for b in blocks):
                blocks.append((s, e))
                break


def build() -> tuple:
    rng_people, rng_rooms = random.Random(SEED), random.Random(SEED + 1)
    busy = {pid: [] for pid, *_ in PEOPLE}
    for pid, _n, _a, _o, tz, ws, we in PEOPLE:
        d = COVER_FROM - dt.timedelta(days=1)
        while d <= COVER_TO + dt.timedelta(days=1):
            if d.weekday() < 5:  # 當地週一到週五
                n = rng_people.choices([0, 1, 2, 3], weights=[1, 3, 3, 2])[0]
                place(rng_people, busy[pid], n, local_to_tpe(d, ws, tz), local_to_tpe(d, we, tz))
            d += dt.timedelta(days=1)

    cal = json.loads((LAB / "data" / "calendar.json").read_text(encoding="utf-8"))
    rooms = {r: [] for r in ROOMS}
    for b in cal["bookings"]:
        s, e = parse(f"{b['date']}T{b['start']}"), parse(f"{b['date']}T{b['end']}")
        rooms[b["room"]].append((s, e))
        who = b["by"].lower()
        busy[who] = [x for x in busy[who] if not overlaps(x, (s, e))] + [(s, e)]
    d = COVER_FROM
    while d <= COVER_TO:
        if d.weekday() < 5:
            for r in ROOMS:
                n = rng_rooms.choices([0, 1, 2], weights=[1, 2, 2])[0]
                place(rng_rooms, rooms[r], n, local_to_tpe(d, "09:00", "Asia/Taipei"), local_to_tpe(d, "18:00", "Asia/Taipei"))
        d += dt.timedelta(days=1)

    for tid, kind, whos, s_, e_, _note in TRAPS:
        iv = (parse(s_), parse(e_))
        for w in whos:
            target = rooms[w] if w in rooms else busy[w]
            target[:] = [x for x in target if not overlaps(x, iv)]
            if kind == "add":
                target.append(iv)

    def dump(blocks):
        return [{"start": iso(s), "end": iso(e)} for s, e in sorted(set(blocks)) if in_cover(s)]

    directory = {
        "tenant": "北辰設計（虛構）",
        "requester": "alice",
        "now": NOW,
        "now_weekday": "星期三",
        "timezone": "Asia/Taipei",
        "room_hours": ["08:00", "20:00"],
        "rooms": ROOMS,
        "equipment_names": {"screen": "螢幕", "video": "視訊設備", "whiteboard": "白板"},
        "people": [{"person_id": pid, "name": n, "aliases": al, "office": o, "timezone": tz,
                    "work_hours": [ws, we], "work_days": "週一到週五（當地）"}
                   for pid, n, al, o, tz, ws, we in PEOPLE],
    }
    freebusy = {
        "generated_by": "scripts/gen_scheduler_data.py",
        "seed": SEED,
        "timezone": "Asia/Taipei",
        "now": NOW,
        "coverage": [COVER_FROM.isoformat(), COVER_TO.isoformat()],
        "note": "只有忙碌區段的起訖（台北時間，半開區間），沒有標題、沒有與會者、沒有地點。",
        "people": {pid: dump(busy[pid]) for pid, *_ in PEOPLE},
        "rooms": {r: dump(rooms[r]) for r in ROOMS},
    }
    return directory, freebusy


def intersect_work(pids: list, day: dt.date) -> list:
    """台北日期 day 當天，這些人當地工作時間的交集（台北時間的分鐘區間，忽略忙碌）。"""
    lo, hi = dt.datetime.combine(day, dt.time(0, 0), TPE), dt.datetime.combine(day, dt.time(23, 59), TPE)
    cur = [(lo, hi)]
    info = {p[0]: p for p in PEOPLE}
    for pid in pids:
        _, _n, _a, _o, tz, ws, we = info[pid]
        spans = []
        for k in (-1, 0, 1):
            ld = day + dt.timedelta(days=k)
            if ld.weekday() < 5:
                spans.append((local_to_tpe(ld, ws, tz), local_to_tpe(ld, we, tz)))
        cur = [(max(a[0], b[0]), min(a[1], b[1])) for a in cur for b in spans if max(a[0], b[0]) < min(a[1], b[1])]
    return [(a.strftime("%H:%M"), b.strftime("%H:%M")) for a, b in cur]


def assert_facts() -> None:
    d = dt.date(2026, 12, 9)  # 下週三
    assert intersect_work(["alice", "ken_sato", "emma"], d) == [("16:00", "17:00")], intersect_work(["alice", "ken_sato", "emma"], d)
    assert intersect_work(["alice", "oliver"], d) == [("17:00", "18:00")]
    assert intersect_work(["alice", "ken_sato", "oliver"], d) == []
    assert intersect_work(["alice", "jake"], d) == [] and intersect_work(["alice", "priya"], d) == []
    assert intersect_work(["alice", "minji", "yumi"], d) == [("09:00", "17:00")]
    assert intersect_work(["alice", "emma"], d) == [("16:00", "18:00")]
    assert intersect_work(["alice", "minji", "emma"], d) == [("16:00", "17:00")]
    assert intersect_work(["alice", "minji", "oliver"], d) == []
    for tz, off in (("Asia/Tokyo", 9), ("Asia/Seoul", 9), ("Europe/London", 0), ("America/New_York", -5)):
        assert dt.datetime(2026, 12, 9, 12, tzinfo=ZoneInfo(tz)).utcoffset() == dt.timedelta(hours=off), tz


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    assert_facts()
    directory, freebusy = build()
    files = {"directory.json": directory, "freebusy.json": freebusy}
    texts = {k: json.dumps(v, ensure_ascii=False, indent=1) + "\n" for k, v in files.items()}
    if a.check:
        bad = [k for k, t in texts.items() if not (OUT / k).exists() or (OUT / k).read_text(encoding="utf-8") != t]
        print("一致" if not bad else f"不一致：{bad}")
        return 1 if bad else 0
    OUT.mkdir(parents=True, exist_ok=True)
    for k, t in texts.items():
        (OUT / k).write_text(t, encoding="utf-8")
    n_busy = sum(len(v) for v in freebusy["people"].values())
    n_room = sum(len(v) for v in freebusy["rooms"].values())
    print(f"directory.json：{len(directory['people'])} 人；freebusy.json：個人忙碌 {n_busy} 段、會議室預約 {n_room} 筆；陷阱 {len(TRAPS)} 條")
    return 0


if __name__ == "__main__":
    sys.exit(main())
