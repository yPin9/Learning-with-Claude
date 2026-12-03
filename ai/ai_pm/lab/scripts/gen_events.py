#!/usr/bin/env python3
"""產生 data/events.db：「一句話訂會議室」課程用的合成產品事件資料（SQLite）。

這個資料庫裡的一切都是合成的：36 家租戶、約 2,000 位使用者、會議室、預約與事件，
全部由這支腳本用固定 seed 的 random.Random 依下面寫明的機率模型產生，不來自任何真實
系統；公司名稱都是虛構的。只用標準函式庫。

用法（在 lab/ 底下）：
  uv run python scripts/gen_events.py                  # 產生 data/events.db（seed 20261202）
  uv run python scripts/gen_events.py --verify         # 在暫存目錄重建一次，核對和 data/events.db 內容相同
  uv run python scripts/gen_events.py --out /tmp/x.db --off mobile_dup   # 關掉某個刻意放的訊號，另存一份

同一個 seed、同一個 Python（3.12.15）每次產生的內容完全相同（印出的 content_sha256
跨環境成立）；同一個 SQLite 函式庫版本下，連檔案位元組都相同。
資料表與欄位說明、刻意放的訊號見 data/README.md；事件屬性規格見 artifacts/events.md。
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import os
import pathlib
import random
import sqlite3
import sys
import tempfile

LAB = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_OUT = LAB / "data" / "events.db"
DEFAULT_SEED = 20261202
SEED = DEFAULT_SEED

BASE_START, BASE_END = dt.date(2026, 9, 1), dt.date(2026, 11, 30)      # 基準期（功能上線前，只有表單）
PILOT_START, PILOT_END = dt.date(2027, 1, 4), dt.date(2027, 1, 29)     # 模擬試點期（未來情境）

# ---- 課程規格（Ch 2 的貫穿案例）沒有規定、由這支腳本自己決定的設定；課程定案若不同，改這裡再重新產生 ----
PILOT_PROMPT_VERSION = "booking_v2"      # 試點跑的 prompt 版本
PILOT_MODEL = "claude-haiku-5-5"         # lab/README.md：產品功能本身用 Haiku 5.5
T01_OFFICES = ["Taipei", "Tokyo", "Seoul"]  # 北辰設計的據點（Ch 2 的案例只寫台北辦公室）
PRICE_IN, PRICE_OUT = 0.10 / 1e6, 0.50 / 1e6  # Haiku 5.5 每 token 美元（lab/README.md，以 2026-11 官方價目為準）

# ---- 刻意放進資料、讓章節有東西可教的訊號；--off 可以個別關掉 ----
SIGNALS = {
    "mobile_dup": True,        # 2026-11-02 起手機 App 5.4.0 的 room_filter_used 每次送兩筆（埋點錯誤）
    "reschedule": True,        # 約 1% 的預約被「改期」：取消後幾分鐘內重訂同一天（重訂率會把它也算進去）
    "jan_season": True,        # 試點期（2027-01）兩組的會議與幽靈預約都變多（年初規劃加尾牙季），對照組才看得出不是功能造成
    "novelty": True,           # treatment 的一句話使用率第 1 週最高，之後逐週下降
    "latency_incident": True,  # 2027-01-20、01-21 模型延遲約 3 倍（模擬上游變慢）
}

OFFICE_TZ = {"Taipei": "Asia/Taipei", "Hsinchu": "Asia/Taipei", "Taichung": "Asia/Taipei",
             "Tainan": "Asia/Taipei", "Kaohsiung": "Asia/Taipei", "Tokyo": "Asia/Tokyo",
             "Seoul": "Asia/Seoul", "London": "Europe/London", "New York": "America/New_York"}
OVERSEAS = ("Tokyo", "Seoul", "London", "New York")

# 租戶（全部虛構）：名稱、使用者數、方案、區域、據點（第一個是放會議室的台灣辦公室）、會議室命名風格、
# 是否設定行政聯絡窗口（一句話婉拒卡會多一個「聯絡行政」退路）、開通日
TENANTS = [
    ("北辰設計", 64, "pro", "north", T01_OFFICES, "canonical", True, "2025-03-10"),
    ("青禾科技", 160, "enterprise", "north", ["Hsinchu", "Tokyo", "New York"], "number", True, "2024-05-06"),
    ("遠岫建築", 50, "pro", "north", ["Taipei"], "mountain", False, "2025-08-18"),
    ("嵐橋物流", 112, "enterprise", "central", ["Taichung", "Seoul"], "city", True, "2024-09-02"),
    ("澄光醫材", 82, "pro", "north", ["Taipei", "London"], "nature", True, "2025-01-13"),
    ("木樨文創", 34, "basic", "north", ["Taipei"], "nature", False, "2025-11-03"),
    ("碧漪生技", 100, "enterprise", "north", ["Taipei", "Tokyo"], "mountain", True, "2024-03-18"),
    ("拓谷資訊", 76, "pro", "north", ["Taipei", "Seoul", "Tokyo"], "city", True, "2025-04-21"),
    ("霽月顧問", 38, "pro", "north", ["Taipei", "London", "New York"], "city", True, "2025-06-09"),
    ("鷺洲食品", 66, "pro", "south", ["Kaohsiung"], "number", False, "2024-11-11"),
    ("赤硯行銷", 39, "basic", "north", ["Taipei"], "nature", False, "2026-01-12"),
    ("雲杉軟體", 90, "enterprise", "north", ["Taipei", "Tokyo", "London"], "city", True, "2024-07-01"),
    ("潮汐能源", 58, "pro", "south", ["Kaohsiung", "Tokyo"], "number", True, "2025-02-24"),
    ("鐵杉精密", 70, "pro", "central", ["Taichung"], "mountain", False, "2024-10-14"),
    ("白鷺會計", 28, "basic", "north", ["Taipei"], "number", False, "2026-02-23"),
    ("星渚遊戲", 62, "pro", "north", ["Taipei", "Seoul"], "city", True, "2025-05-05"),
    ("柚子影像", 24, "basic", "north", ["Taipei"], "nature", False, "2026-03-16"),
    ("墨田工業", 80, "enterprise", "central", ["Taichung", "Tokyo"], "number", True, "2024-08-12"),
    ("松濤法律", 31, "pro", "north", ["Taipei", "New York"], "nature", True, "2025-09-29"),
    ("弦樂教育", 40, "basic", "central", ["Taichung"], "nature", False, "2025-12-01"),
    ("晨曦旅遊", 37, "basic", "south", ["Kaohsiung", "Tokyo", "Seoul"], "city", False, "2025-07-14"),
    ("葉脈綠能", 46, "pro", "south", ["Tainan"], "mountain", False, "2025-10-20"),
    ("南灣海運", 54, "pro", "south", ["Kaohsiung", "Seoul"], "number", True, "2024-12-09"),
    ("銀杏人資", 26, "basic", "north", ["Taipei"], "nature", False, "2026-04-13"),
    ("蔚藍數據", 68, "pro", "north", ["Taipei", "London"], "city", True, "2025-03-31"),
    ("楓林出版", 22, "basic", "north", ["Taipei"], "nature", False, "2026-05-18"),
    ("山嵐電子", 96, "enterprise", "north", ["Hsinchu", "Tokyo", "New York"], "number", True, "2024-04-15"),
    ("鹿野茶業", 19, "basic", "south", ["Tainan"], "nature", False, "2026-06-08"),
    ("稻穗農科", 33, "basic", "central", ["Taichung"], "mountain", False, "2025-10-06"),
    ("琥珀家居", 42, "pro", "central", ["Taichung"], "nature", False, "2025-12-15"),
    ("晴川工程", 48, "pro", "south", ["Kaohsiung"], "number", False, "2025-01-20"),
    ("微光光電", 84, "enterprise", "north", ["Hsinchu", "Seoul"], "number", True, "2024-06-17"),
    ("綠蔭建設", 40, "pro", "central", ["Taichung"], "mountain", False, "2025-04-07"),
    ("海鷗通訊", 55, "pro", "north", ["Taipei", "Tokyo"], "city", True, "2026-09-14"),     # 基準期內開通
    ("和風餐飲", 38, "basic", "south", ["Kaohsiung"], "nature", False, "2026-10-05"),       # 基準期內開通
    ("鯨落創投", 23, "pro", "north", ["Taipei", "New York", "London"], "city", True, "2026-10-26"),  # 基準期內開通
]

# 試點：10 組配對（規模、是否有海外據點、會議室命名相近），每組一家進 treatment、一家進 control；
# T01 北辰設計是示範租戶，固定進 treatment，其他配對用 seed 抽。
PILOT_PAIRS = [("T01", "T08"), ("T02", "T27"), ("T04", "T32"), ("T07", "T18"),
               ("T12", "T25"), ("T13", "T23"), ("T05", "T16"), ("T10", "T14"), ("T03", "T31"), ("T22", "T33")]

ROOM_NAMES = {
    "city": ["Taipei", "Tokyo", "Seoul", "London", "New York", "Osaka", "Paris", "Berlin", "Sydney", "Hanoi"],
    "mountain": ["玉山", "雪山", "合歡", "奇萊", "南湖", "大霸", "秀姑巒", "北大武", "觀音", "七星"],
    "number": ["3A", "3B", "3C", "5A", "5B", "5C", "7A", "7B", "9A", "9B"],
    "nature": ["松", "竹", "梅", "蘭", "菊", "楓", "櫻", "杉", "柏", "榕"],
}
CANONICAL_ROOMS = [("Taipei", 6, ["screen"]), ("Tokyo", 12, ["video", "whiteboard"]), ("Seoul", 4, [])]
EQUIP_ORDER = ("screen", "video", "whiteboard")

WEEKDAY_FACTOR = [1.15, 1.10, 1.00, 1.00, 0.80, 0.05, 0.03]  # 週一到週日
HOUR_W = [(7, 1), (8, 4), (9, 9), (10, 10), (11, 8), (12, 4), (13, 7), (14, 9), (15, 8), (16, 7),
          (17, 5), (18, 3), (19, 2), (20, 1), (21, 1)]
START_SLOTS = [480 + 30 * i for i in range(24)]  # 08:00–19:30，每 30 分鐘
START_W = [2, 2, 6, 6, 10, 7, 7, 4, 2, 3, 5, 6, 10, 7, 8, 6, 6, 4, 3, 2, 1, 1, 1, 0.5]
DURATIONS, DURATION_W = [30, 60, 90, 120, 180, 240], [20, 50, 12, 12, 4, 2]
GHOST_BY_LEAD = [(0, 0.075), (1, 0.14), (2, 0.22), (7, 0.31)]  # 提前天數下限 → 沒來也沒取消的機率


def sub_rng(*key) -> random.Random:
    """每個階段、每個實體各自一條亂數流：調整某個訊號不會連帶改動其他數字。"""
    h = hashlib.sha256("\x1f".join(str(k) for k in (SEED,) + key).encode()).digest()
    return random.Random(int.from_bytes(h[:8], "big"))


def lognorm(r, median, sigma):
    return r.lognormvariate(math.log(median), sigma)


def poisson(r, lam):
    if lam <= 0:
        return 0
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= r.random()
        if p <= limit:
            return k
        k += 1


def daterange(a, b):
    d = a
    while d <= b:
        yield d
        d += dt.timedelta(days=1)


def fmt(t: dt.datetime) -> str:
    return t.strftime("%Y-%m-%d %H:%M:%S")


def at(day: dt.date, minute: int) -> dt.datetime:
    return dt.datetime.combine(day, dt.time()) + dt.timedelta(minutes=minute)


def next_workday(d):
    d += dt.timedelta(days=1)
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


def to_workday(d):
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


class Obj:
    """之後才編號的物件（session、booking）：先用 key 排序，最後依時間給 id。"""
    def __init__(self, **kw):
        self.id = None
        self.__dict__.update(kw)


# --------------------------------------------------------------------------- 世界：租戶、會議室、使用者
def build_world():
    r = sub_rng("world")
    tenants, rooms, users = [], [], []
    uid = 0
    for i, (name, n_users, plan, region, offices, style, admin_contact, onboard) in enumerate(TENANTS, 1):
        tid = f"T{i:02d}"
        seats = int(math.ceil(n_users * r.uniform(1.05, 1.30) / 5.0) * 5)
        overseas = [o for o in offices if o in OVERSEAS]
        t = Obj(tid=tid, name=name, seats=seats, plan=plan, region=region, offices=offices, style=style,
                admin_contact=admin_contact, onboard=dt.date.fromisoformat(onboard), overseas=overseas,
                rooms=[], new=dt.date.fromisoformat(onboard) >= BASE_START)
        # 會議室
        if style == "canonical":
            specs = CANONICAL_ROOMS
        else:
            n_rooms = max(3, min(10, round(n_users / 13)))
            names = list(ROOM_NAMES[style])
            if style == "city":  # 用城市命名的公司，據點城市一定也是房名（歧義來源）
                names = [o for o in overseas if o in names] + [x for x in names if x not in overseas]
                names = names[:n_rooms]
                r.shuffle(names)
            else:
                names = names[:n_rooms]
            caps = sorted([4, 6, 6, 8, 10, 12, 4, 6, 16, 20][:n_rooms])
            specs = []
            for nm, cap in zip(names, caps):
                eq = []
                if cap >= 8:
                    eq = ["screen", "video"] + (["whiteboard"] if r.random() < 0.6 else [])
                elif cap == 6:
                    eq = ["screen"] + (["video"] if r.random() < 0.3 else []) + (["whiteboard"] if r.random() < 0.3 else [])
                elif r.random() < 0.4:
                    eq = ["screen"]
                specs.append((nm, cap, [e for e in EQUIP_ORDER if e in eq]))
            if not any("video" in eq for _, _, eq in specs):
                nm, cap, eq = specs[-1]
                specs[-1] = (nm, cap, [e for e in EQUIP_ORDER if e in eq + ["video"]])
        for nm, cap, eq in specs:
            rm = Obj(name=nm, capacity=cap, equipment=eq)
            t.rooms.append(rm)
            rooms.append((tid, nm, cap, json.dumps(eq)))
        t.city_rooms = style in ("city", "canonical")
        tenants.append(t)
        # 使用者
        n_admin = 1 + (n_users >= 60) + (n_users >= 120)
        n_ea = (n_users >= 40) + (n_users >= 100)
        n_over = round(n_users * 0.09) if overseas else 0
        roles = ["office_admin"] * n_admin + ["exec_assistant"] * n_ea + ["employee"] * (n_users - n_admin - n_ea)
        r.shuffle(roles)
        over_idx = [k for k, role in enumerate(roles) if role == "employee"][:n_over]
        for k, role in enumerate(roles):
            uid += 1
            tz = "Asia/Taipei"
            if k in over_idx:
                tz = OFFICE_TZ[overseas[over_idx.index(k) % len(overseas)]]
            if t.new:  # 基準期內開通的租戶：兩週內陸續註冊
                signup = t.onboard + dt.timedelta(days=r.choices(range(14), [8, 6, 5, 4, 3, 2, 2, 1, 1, 1, 1, 1, 1, 1])[0])
            elif r.random() < 0.10:  # 新進員工：基準期內註冊
                signup = BASE_START + dt.timedelta(days=r.randrange((BASE_END - BASE_START).days + 1))
            else:
                last = dt.date(2026, 8, 31)
                off = min(int(r.expovariate(1 / 25.0)), (last - t.onboard).days)
                signup = t.onboard + dt.timedelta(days=max(0, off))
            ur = sub_rng("user", uid)
            if role == "office_admin":
                rate = ur.gammavariate(3.0, 0.25)
            elif role == "exec_assistant":
                rate = ur.gammavariate(3.0, 0.20)
            elif ur.random() < 0.25:
                rate = 0.004
            else:
                rate = ur.gammavariate(1.2, 0.055)
            if tz != "Asia/Taipei":
                rate *= 0.35
            u_m = ur.random()
            p_mobile = 0.10 if u_m < 0.50 else (0.45 if u_m < 0.82 else 0.85)
            if role != "employee":
                p_mobile *= 0.5
            churn_day = ur.randint(14, 35) if ur.random() < 0.30 else None
            app_update = dt.date(2026, 11, 2) + dt.timedelta(
                days=ur.choices([0, 1, 2, 3, 5, 8, 13, 21, 999], [30, 15, 10, 8, 8, 8, 6, 5, 10])[0])
            nl_aff = ur.choices([0.0, 0.6, 1.0, 1.5], [25, 25, 30, 20])[0]
            users.append(Obj(uid=f"U{uid:05d}", tenant=t, signup=signup, role=role, tz=tz, rate=rate,
                             p_mobile=p_mobile, churn_day=churn_day, app_update=app_update, nl_aff=nl_aff))
    return tenants, rooms, users


# --------------------------------------------------------------------------- 模擬一個期間
class Period:
    def __init__(self, name, start, end, users, arms=None):
        self.name, self.start, self.end, self.users, self.arms = name, start, end, users, arms or {}
        self.occ = {}          # (tenant, room, day) → [(start_min, end_min)]：還沒取消的預約佔住的時段
        self.bookings = []
        self.sessions = []
        self.events = []       # (ts, seq, user_id, tenant_id, name, props)
        self.requests = 0

    def emit(self, t, user, name, props):
        self.events.append((t, len(self.events), user.uid, user.tenant.tid, name, props))

    # ---- 會議需求與找房
    def draw_need(self, r, u, t0):
        t = u.tenant
        if u.tz != "Asia/Taipei":
            remote = True
        else:
            p = 0.28 if t.overseas else 0.05
            if u.role == "exec_assistant":
                p *= 1.4
            remote = r.random() < p
        attendees = r.choices([2, 3, 4, 5, 6, 7, 8, 10, 12, 15], [18, 16, 14, 10, 10, 6, 7, 8, 6, 5])[0]
        maxcap = max(rm.capacity for rm in t.rooms)
        if attendees > maxcap and r.random() < 0.9:
            attendees = maxcap
        needs = []
        if remote and r.random() < 0.92:
            needs.append("video")
        if not remote and r.random() < 0.25:
            needs.append("screen")
        if r.random() < 0.08:
            needs.append("whiteboard")
        kind = r.choices(["same", "next", "2-6", "7-14"], [30, 28, 30, 12])[0]
        day = self.pick_day(r, kind, t0)
        if day is None:
            return None
        weights = list(START_W)
        far = [o for o in t.overseas if o in ("London", "New York")]
        if remote and far:  # 和倫敦、紐約開會：時段集中在重疊的上班時間
            if "London" in far:
                weights = [w * (3 if s >= 900 else 1) for s, w in zip(START_SLOTS, weights)]
            else:
                weights = [w * (3 if s <= 570 else 1) for s, w in zip(START_SLOTS, weights)]
        slots = START_SLOTS
        if day == t0.date():
            earliest = (t0.hour * 60 + t0.minute + 20 + 29) // 30 * 30
            pairs = [(s, w) for s, w in zip(slots, weights) if s >= earliest]
            if not pairs:
                day = next_workday(t0.date())
                if day > self.end:
                    return None
                pairs = list(zip(slots, weights))
            slots, weights = [p[0] for p in pairs], [p[1] for p in pairs]
        s_min = r.choices(slots, weights)[0]
        dur = r.choices(DURATIONS, DURATION_W)[0]
        dur = min(dur, 1200 - s_min)
        return Obj(remote=remote, attendees=attendees, needs=needs, day=day, s_min=s_min, dur=dur)

    def pick_day(self, r, kind, t0):
        d0 = t0.date()
        for k in (kind, "next", "same"):
            if k == "same":
                day = d0 if d0.weekday() < 5 else None
            elif k == "next":
                day = next_workday(d0)
            elif k == "2-6":
                day = to_workday(d0 + dt.timedelta(days=r.randint(2, 6)))
            else:
                day = to_workday(d0 + dt.timedelta(days=r.randint(7, 14)))
            if day is not None and day <= self.end:
                return day
        return None

    def fits(self, t, need):
        return [rm for rm in t.rooms if rm.capacity >= need.attendees and all(n in rm.equipment for n in need.needs)]

    def free(self, tid, room, day, s, e):
        return all(not (s < b and a < e) for a, b in self.occ.get((tid, room, day), ()))

    def find_slot(self, r, t, need, now):
        rooms = sorted(self.fits(t, need), key=lambda rm: (rm.capacity, rm.name))
        if not rooms:
            return None
        if len(rooms) > 1 and r.random() < 0.3:
            rooms.insert(0, rooms.pop(r.randrange(len(rooms))))
        for shift in (0, 30, -30, 60, -60, 90, -90):
            s = need.s_min + shift
            e = s + need.dur
            if s < 480 or e > 1200:
                continue
            if need.day == now.date() and s < now.hour * 60 + now.minute + 15:
                continue
            for rm in rooms:
                if self.free(t.tid, rm.name, need.day, s, e):
                    return (rm.name, need.day, s, e)
        return None

    def wrong_slot(self, r, t, need, right, now):
        room, day, s, e = right
        if need.remote and r.random() < 0.45:  # 時區換算錯：差一小時
            for shift in r.sample([60, -60], 2):
                s2, e2 = s + shift, e + shift
                if s2 >= 480 and e2 <= 1200 and not (day == now.date() and s2 < now.hour * 60 + now.minute + 15) \
                        and self.free(t.tid, room, day, s2, e2):
                    return (room, day, s2, e2)
        others = [rm for rm in t.rooms if rm.name != room]
        others.sort(key=lambda rm: (rm.name not in t.offices, all(n in rm.equipment for n in need.needs), rm.name))
        for rm in others:  # 訂錯房：先錯在「和據點同名的房間」，再錯在設備或容量不合的房間
            if self.free(t.tid, rm.name, day, s, e):
                return (rm.name, day, s, e)
        return None

    def p_wrong(self, u, need, device):
        p = 0.026
        if need.remote:
            p *= 2.4
        if device == "mobile":
            p *= 1.5
        if u.tenant.city_rooms and u.tenant.overseas:
            p *= 1.6
        if u.tz != "Asia/Taipei":
            p *= 1.5
        return min(p, 0.3)

    def create_booking(self, s, slot, need, t, via, request=None):
        room, day, a, b = slot
        self.occ.setdefault((s.user.tenant.tid, room, day), []).append((a, b))
        bk = Obj(key=(s.key, len(self.bookings)), user=s.user, tenant=s.user.tenant, room=room,
                 start=at(day, a), end=at(day, b), created=t, via=via, remote=need.remote,
                 attendees=need.attendees, session=s, request=request, cancelled=None, checked_in=0,
                 status="confirmed", kind="normal")
        self.bookings.append(bk)
        props = {"booking_id": bk, "session_id": s, "device": s.device, "room": room,
                 "start_ts": fmt(bk.start), "end_ts": fmt(bk.end), "attendees": need.attendees,
                 "created_via": via, "has_remote_tz": need.remote}
        if request is not None:
            props["request_id"] = request
        self.emit(t, s.user, "booking_created", props)
        return bk

    def client(self, s, **extra):
        return {"session_id": s, "device": s.device, "app_version": s.app_version, **extra}

    def cancel(self, bk, t, s):
        bk.cancelled, bk.status = t, "cancelled"
        iv = self.occ.get((bk.tenant.tid, bk.room, bk.start.date()), [])
        span = (bk.start.hour * 60 + bk.start.minute, bk.end.hour * 60 + bk.end.minute)
        if span in iv:  # 取消後時段空出來（R1 只管沒取消的預約）
            iv.remove(span)
        self.emit(t, bk.user, "booking_cancelled", {
            "booking_id": bk, "session_id": s, "device": s.device,
            "minutes_before_start": int((bk.start - t).total_seconds() // 60)})

    # ---- session
    def new_session(self, u, t0, key, device=None, kind="booking"):
        r = sub_rng("device", self.name, *key)
        if device is None:
            p = u.p_mobile * (1.6 if t0.weekday() >= 5 else 1.0)
            device = "mobile" if r.random() < min(p, 0.95) else "web"
        if self.name == "pilot":
            ver = "5.5.0" if device == "mobile" else "2027.01"
        elif device == "mobile":
            ver = "5.4.0" if t0.date() >= u.app_update else "5.3.2"
        else:
            ver = t0.strftime("%Y.%m")
        s = Obj(key=key, user=u, t0=t0, device=device, app_version=ver, kind=kind)
        self.sessions.append(s)
        return s

    def form_flow(self, r, s, t, intent=None, view=True):
        """表單流程：booking_page_viewed → room_filter_used → booking_form_submitted → booking_created。"""
        u, mob = s.user, s.device == "mobile"
        if view:
            self.emit(t, u, "booking_page_viewed", self.client(s))
        if intent is None:
            intent = r.random() < (0.66 if mob else 0.76)
        need = self.draw_need(r, u, t) if intent else None
        if need is None:  # 只是來看看空檔
            if r.random() < 0.55:
                t += dt.timedelta(seconds=lognorm(r, 28 if mob else 18, 0.5))
                self.emit(t, u, "room_filter_used", self.client(s, filters=["date", "time"], result_count=r.randint(0, 6)))
            return t
        if r.random() < 0.94:
            t += dt.timedelta(seconds=lognorm(r, 28 if mob else 18, 0.5))
            filters = ["date"] + (["time"] if r.random() < 0.8 else [])
            if r.random() < (0.7 if need.attendees >= 5 else 0.3):
                filters.append("capacity")
            if need.needs and r.random() < 0.75:
                filters.append("equipment")
            fits = self.fits(u.tenant, need)
            n_free = sum(self.free(u.tenant.tid, rm.name, need.day, need.s_min, need.s_min + need.dur) for rm in fits)
            self.emit(t, u, "room_filter_used", self.client(s, filters=filters, result_count=n_free))
        t += dt.timedelta(seconds=lognorm(r, 85 if mob else 60, 0.6) * (1.4 if need.remote else 1.0))
        slot = self.find_slot(r, u.tenant, need, t)
        if slot is None or r.random() < (0.18 if mob else 0.06):
            return t  # 沒有可行的房間，或填到一半放棄
        t += dt.timedelta(seconds=lognorm(r, 75 if mob else 55, 0.5))
        wrong = None
        if r.random() < self.p_wrong(u, need, s.device):
            wrong = self.wrong_slot(r, u.tenant, need, slot, t)
        first = wrong or slot
        sub = {"room": first[0], "start_ts": fmt(at(first[1], first[2])), "end_ts": fmt(at(first[1], first[3])),
               "attendees": need.attendees}
        if r.random() < (0.09 if mob else 0.05):  # 第一次送出被擋（欄位漏填之類），再送一次
            self.emit(t, u, "booking_form_submitted", self.client(s, **sub))
            if r.random() < 0.2:
                return t
            t += dt.timedelta(seconds=r.uniform(15, 60))
        self.emit(t, u, "booking_form_submitted", self.client(s, **sub))
        t += dt.timedelta(seconds=r.choice([1, 1, 2]))
        bk = self.create_booking(s, first, need, t, "form")
        if wrong is not None:
            self.rebook(r, s, bk, slot, need, t)
        return t

    def rebook(self, r, s, bad, right, need, t):
        """訂錯房（或錯時段）：幾分鐘內取消，再用表單重訂同一天的正確預約。"""
        bad.kind = "wrong"
        t += dt.timedelta(seconds=r.uniform(60, 480))
        self.cancel(bad, t, s)
        t += dt.timedelta(seconds=r.uniform(20, 200))
        u = s.user
        if r.random() < 0.6:
            self.emit(t, u, "room_filter_used", self.client(s, filters=["date", "time"], result_count=r.randint(1, 4)))
            t += dt.timedelta(seconds=r.uniform(10, 40))
        if not self.free(u.tenant.tid, right[0], right[1], right[2], right[3]):
            right = self.find_slot(r, u.tenant, need, t)
            if right is None:
                return t
        self.emit(t, u, "booking_form_submitted", self.client(s, room=right[0], start_ts=fmt(at(right[1], right[2])),
                                                             end_ts=fmt(at(right[1], right[3])), attendees=need.attendees))
        t += dt.timedelta(seconds=1)
        bk = self.create_booking(s, right, need, t, "form")
        bk.kind = "rebooked"
        return t

    # ---- 一句話（只在試點的 treatment）
    def nl_flow(self, r, s, t, day_factor):
        u, mob = s.user, s.device == "mobile"
        self.emit(t, u, "booking_page_viewed", self.client(s))
        need = self.draw_need(r, u, t)
        t += dt.timedelta(seconds=lognorm(r, 20 if mob else 15, 0.45))
        self.requests += 1
        req = "req_%012x" % r.getrandbits(48)
        self.emit(t, u, "nl_request_submitted", self.client(s, request_id=req, char_count=r.randint(9, 46)))
        if need is None:  # 問的不是能訂的時段（例如超出期間），模型多半追問或婉拒
            need_ok = False
        else:
            need_ok = True
        turn = 1
        while True:
            act_w = {1: [70, 22, 8], 2: [85, 8, 7]}.get(turn, [90, 0, 10])
            if need_ok and need.remote and turn == 1:
                act_w = [62, 30, 8]
            action = r.choices(["propose", "clarify", "decline"], act_w)[0] if need_ok else r.choice(["clarify", "decline"])
            slot = None
            if action == "propose":
                slot = self.find_slot(r, u.tenant, need, t)
                if slot is None:
                    action = "decline"
            base = 1400 if action == "propose" else 1100
            latency = int(lognorm(r, base, 0.33) * day_factor)
            t += dt.timedelta(milliseconds=latency)
            in_tok = 1650 + 22 * len(u.tenant.rooms) + r.randint(0, 250) + 180 * (turn - 1)
            out_tok = max(60, int(r.gauss({"propose": 170, "clarify": 110, "decline": 130}[action], 25)))
            cost = round(in_tok * PRICE_IN + out_tok * PRICE_OUT, 6)
            self.emit(t, u, "nl_response_shown", self.client(
                s, request_id=req, turn=turn, action=action, prompt_version=PILOT_PROMPT_VERSION, model=PILOT_MODEL,
                latency_ms=latency, cost_usd=cost, input_tokens=in_tok, output_tokens=out_tok))
            slow = latency > 4000
            wrong = None
            if action == "propose" and r.random() < 0.6 * self.p_wrong(u, need, "web"):
                wrong = self.wrong_slot(r, u.tenant, need, slot, t)
            # 讚／倒讚
            if r.random() < (0.10 if not slow else 0.30):
                p_down = {"propose": 0.18, "clarify": 0.25, "decline": 0.45}[action]
                reason = {"propose": "other", "clarify": "misunderstood", "decline": "misunderstood"}[action]
                if wrong is not None:
                    p_down, reason = 0.4, ("wrong_room" if wrong[0] != slot[0] else "wrong_time")
                if slow:
                    p_down, reason = min(0.9, p_down + 0.35), "too_slow"
                tf = t + dt.timedelta(seconds=r.uniform(2, 8))
                fb = {"request_id": req, "turn": turn}
                if r.random() < p_down:
                    fb["rating"] = "down"
                    if r.random() < 0.7:
                        fb["reason"] = reason
                else:
                    fb["rating"] = "up"
                self.emit(tf, u, "nl_feedback", self.client(s, **fb))
            if action == "decline":
                offered = ["form", "contact_admin"] if u.tenant.admin_contact else ["form"]
                self.emit(t, u, "nl_declined_shown", self.client(s, request_id=req, turn=turn, fallback_offered=offered))
                if r.random() < 0.45 and need_ok:
                    t += dt.timedelta(seconds=r.uniform(5, 15))
                    return self.form_flow(r, s, t, intent=True, view=False)
                return t
            if action == "clarify":
                if turn >= 3 or r.random() > (0.80 if not slow else 0.55):
                    if r.random() < 0.3 and need_ok:
                        return self.form_flow(r, s, t + dt.timedelta(seconds=r.uniform(5, 20)), intent=True, view=False)
                    return t
                t += dt.timedelta(seconds=lognorm(r, 18, 0.5))
                self.emit(t, u, "nl_clarify_answered", self.client(s, request_id=req, turn=turn, char_count=r.randint(2, 24)))
                turn += 1
                need_ok = need is not None
                continue
            # propose
            if slow and r.random() < 0.25:
                return t
            t += dt.timedelta(seconds=lognorm(r, 9, 0.5))
            fields = []
            final = slot
            if wrong is not None and r.random() < 0.55:  # 使用者發現提案錯了，自己改
                fields = ["room"] if wrong[0] != slot[0] else ["start", "end"]
            elif wrong is None and r.random() < 0.12:
                fields = [r.choices(["end", "attendees", "start", "room", "date"], [40, 30, 15, 10, 5])[0]]
            elif wrong is not None:
                final = wrong  # 沒發現，照錯的提案確認
            for f in fields:
                t += dt.timedelta(seconds=lognorm(r, 12, 0.5))
                self.emit(t, u, "nl_proposal_edited", self.client(s, request_id=req, turn=turn, field=f))
            if r.random() < 0.06:  # 中途被打斷，過幾分鐘才回來確認
                t += dt.timedelta(seconds=r.uniform(150, 600))
            if r.random() > (0.84 if not slow else 0.7):
                if r.random() < 0.35:
                    return self.form_flow(r, s, t + dt.timedelta(seconds=r.uniform(5, 20)), intent=True, view=False)
                return t
            if not self.free(u.tenant.tid, final[0], final[1], final[2], final[3]):
                return t
            t += dt.timedelta(seconds=r.uniform(1, 4))
            self.emit(t, u, "nl_proposal_confirmed", self.client(s, request_id=req, turn=turn, edited=bool(fields)))
            t += dt.timedelta(seconds=1)
            bk = self.create_booking(s, final, need, t, "nl", request=req)
            if final is wrong and wrong is not None:
                self.rebook(r, s, bk, slot, need, t)
            return t

    # ---- 逐使用者逐日排 session，依時間先後模擬（先來先訂）
    def schedule(self):
        plan = []
        for u in self.users:
            r = sub_rng("sched", self.name, u.uid)
            onboard_day = None
            if self.start <= u.signup <= self.end:
                ro = sub_rng("onboard", self.name, u.uid)
                if ro.random() < 0.72:
                    onboard_day = to_workday(u.signup + dt.timedelta(days=ro.randint(0, 4)))
            for d in daterange(self.start, self.end):
                if d < u.signup:
                    continue
                lam = u.rate * WEEKDAY_FACTOR[d.weekday()]
                if self.name == "pilot" and SIGNALS["jan_season"]:
                    lam *= 1.3
                age = (d - u.signup).days
                if BASE_START <= u.signup <= BASE_END:  # 基準期內註冊的新使用者：前兩週較活躍，部分之後流失
                    if age < 14:
                        lam *= 1.8
                    if u.churn_day is not None and age >= u.churn_day:
                        lam *= 0.12
                n = poisson(r, lam)
                if d == onboard_day:  # 新使用者開通後第一週內的「試用」那一次
                    n += 1
                for k in range(n):
                    if d.weekday() >= 5:
                        h = r.randint(9, 21)
                    else:
                        h = r.choices([x for x, _ in HOUR_W], [w for _, w in HOUR_W])[0]
                    t0 = dt.datetime.combine(d, dt.time(h, r.randint(0, 59), r.randint(0, 59)))
                    plan.append((t0, u.uid, k, u))
        plan.sort(key=lambda x: (x[0], x[1], x[2]))
        return plan

    def run(self):
        for t0, uid, k, u in self.schedule():
            key = (uid, t0.date().isoformat(), k)
            r = sub_rng("sess", self.name, *key)
            s = self.new_session(u, t0, key)
            arm = self.arms.get(u.tenant.tid)
            if arm == "treatment":
                week = min(3, (t0.date() - self.start).days // 7)
                level = [0.78, 0.60, 0.52, 0.49][week] if SIGNALS["novelty"] else 0.58
                p_nl = min(0.95, level * u.nl_aff * (1.1 if s.device == "mobile" else 0.95))
                slow_day = SIGNALS["latency_incident"] and t0.date() in (dt.date(2027, 1, 20), dt.date(2027, 1, 21))
                if r.random() < p_nl:
                    self.nl_flow(r, s, t0, 3.2 if slow_day else 1.0)
                    continue
            self.form_flow(r, s, t0)

    def reschedule_pass(self):
        """改期：取消一筆提前訂好的預約，幾分鐘內改訂同一天另一個時段。"""
        for bk in list(self.bookings):
            if bk.cancelled or bk.kind != "normal" or (bk.start.date() - bk.created.date()).days < 1:
                continue
            r = sub_rng("resched", self.name, *bk.key[0], bk.key[1])
            if r.random() >= 0.012:
                continue
            lo, hi = bk.created + dt.timedelta(hours=2), bk.start - dt.timedelta(hours=3)
            if hi <= lo:
                continue
            tc = lo + dt.timedelta(seconds=r.uniform(0, (hi - lo).total_seconds()))
            if not (8 <= tc.hour < 21):
                tc = dt.datetime.combine(tc.date(), dt.time(r.randint(9, 17), r.randint(0, 59), r.randint(0, 59)))
                if not (lo < tc < hi):
                    continue
            u = bk.user
            day = bk.start.date()
            a = bk.start.hour * 60 + bk.start.minute
            dur = int((bk.end - bk.start).total_seconds() // 60)
            new = None
            for shift in r.sample([-180, -120, -60, 60, 120, 180], 6):
                s2, e2 = a + shift, a + shift + dur
                if s2 < 480 or e2 > 1200:
                    continue
                need = Obj(remote=bk.remote, attendees=bk.attendees, needs=[], day=day, s_min=s2, dur=dur)
                if self.free(u.tenant.tid, bk.room, day, s2, e2):
                    new = ((bk.room, day, s2, e2), need)
                    break
            if new is None:
                continue
            ms = self.new_session(u, tc, ("resched-m",) + bk.key[0] + (bk.key[1],), kind="manage")
            self.cancel(bk, tc, ms)
            bk.kind = "rescheduled"
            t = tc + dt.timedelta(seconds=r.uniform(60, 360))
            s = self.new_session(u, t, ("resched",) + bk.key[0] + (bk.key[1],), device=ms.device)
            self.emit(t, u, "booking_page_viewed", self.client(s))
            if r.random() < 0.7:
                t += dt.timedelta(seconds=r.uniform(10, 40))
                self.emit(t, u, "room_filter_used", self.client(s, filters=["date", "time"], result_count=r.randint(1, 4)))
            t += dt.timedelta(seconds=r.uniform(40, 150))
            slot, need = new
            self.emit(t, u, "booking_form_submitted", self.client(s, room=slot[0], start_ts=fmt(at(day, slot[2])),
                                                                 end_ts=fmt(at(day, slot[3])), attendees=bk.attendees))
            t += dt.timedelta(seconds=1)
            nb = self.create_booking(s, slot, need, t, "form")
            nb.kind = "after_reschedule"

    def lifecycle(self, season):
        """預約之後：一般取消、報到，或沒來也沒取消（開始後 15 分鐘系統釋放）。"""
        for bk in self.bookings:
            if bk.cancelled:
                continue
            r = sub_rng("life", self.name, *bk.key[0], bk.key[1])
            lead = (bk.start.date() - bk.created.date()).days
            room_for = bk.start - bk.created
            if room_for > dt.timedelta(minutes=30) and r.random() < min(0.16, 0.05 + 0.008 * lead):
                span = (room_for - dt.timedelta(minutes=20)).total_seconds()
                tc = bk.created + dt.timedelta(seconds=600 + r.uniform(0, span))
                if tc.hour < 7:  # 半夜的取消挪到早上（仍須早於開始前 10 分鐘）
                    moved = tc.replace(hour=7)
                    if moved < bk.start - dt.timedelta(minutes=10):
                        tc = moved
                ms = self.new_session(bk.user, tc, ("cancel",) + bk.key[0] + (bk.key[1],), kind="manage")
                self.cancel(bk, tc, ms)
                continue
            p = [g for d, g in GHOST_BY_LEAD if lead >= d][-1]
            p *= {"exec_assistant": 1.25, "office_admin": 1.15}.get(bk.user.role, 1.0)
            if bk.remote:
                p *= 0.8
            p *= season
            if r.random() < p:
                bk.status = "released"
                self.emit(bk.start + dt.timedelta(minutes=15), bk.user, "no_show_released",
                          {"booking_id": bk, "room": bk.room, "release_after_min": 15})
            else:
                bk.checked_in, bk.status = 1, "confirmed"
                off = r.randint(-300, 720)
                self.emit(bk.start + dt.timedelta(seconds=off), bk.user, "checkin_recorded",
                          {"booking_id": bk, "method": "tablet" if r.random() < 0.7 else "app",
                           "minutes_from_start": int(math.floor(off / 60))})

    def finalize(self, sid_prefix, bid_prefix, first_event_id):
        if SIGNALS["mobile_dup"] and self.name == "base":
            for ev in list(self.events):
                p = ev[5]
                if ev[4] == "room_filter_used" and p.get("device") == "mobile" and p.get("app_version") == "5.4.0":
                    self.events.append((ev[0], len(self.events), ev[2], ev[3], ev[4], dict(p)))
        for i, s in enumerate(sorted(self.sessions, key=lambda s: (s.t0, s.user.uid, repr(s.key))), 1):
            s.id = f"{sid_prefix}{i:06d}"
        for i, b in enumerate(sorted(self.bookings, key=lambda b: (b.created, b.user.uid, repr(b.key))), 1):
            b.id = f"{bid_prefix}{i:06d}"
        rows = []
        for n, ev in enumerate(sorted(self.events, key=lambda e: (e[0], e[1])), first_event_id):
            props = {k: (v.id if isinstance(v, Obj) else v) for k, v in ev[5].items()}
            rows.append((n, ev[2], ev[3], fmt(ev[0]), ev[4], json.dumps(props, ensure_ascii=False, separators=(",", ":"))))
        return rows


# --------------------------------------------------------------------------- 檢查
def check_invariants(base, base_rows, pilot, pilot_rows, arms):
    errors = []
    def window(rows, a, b, label):
        lo, hi = fmt(dt.datetime.combine(a, dt.time())), fmt(dt.datetime.combine(b, dt.time(23, 59, 59)))
        bad = [r for r in rows if not (lo <= r[3] <= hi)]
        if bad:
            errors.append(f"{label}：{len(bad)} 筆事件超出期間，例如 {bad[0]}")
    window(base_rows, BASE_START, BASE_END, "events")
    window(pilot_rows, PILOT_START, PILOT_END, "pilot_events")
    for per, rows in ((base, base_rows), (pilot, pilot_rows)):
        live = {}
        for b in per.bookings:
            if not (b.end > b.start):
                errors.append(f"R2 {b.id}")
            if b.start.hour * 60 + b.start.minute < 480 or b.end.hour * 60 + b.end.minute > 1200 or b.end.date() != b.start.date():
                errors.append(f"R3 {b.id}")
            if (b.end - b.start) > dt.timedelta(hours=4):
                errors.append(f"P1 {b.id}")
            if not (b.created <= b.start and per.start <= b.start.date() <= per.end):
                errors.append(f"建立／開始時間不合理 {b.id}")
            if b.cancelled is None:
                live.setdefault((b.tenant.tid, b.room, b.start.date()), []).append(b)
        for k, bs in live.items():
            bs.sort(key=lambda b: b.start)
            for x, y in zip(bs, bs[1:]):
                if y.start < x.end:
                    errors.append(f"R1 重疊 {x.id} {y.id}")
        # 預約 ↔ 事件一一對應
        by = {}
        for r in rows:
            p = json.loads(r[5])
            if "booking_id" in p:
                by.setdefault(p["booking_id"], []).append(r[4])
        for b in per.bookings:
            names = by.get(b.id, [])
            exp = ["booking_created"]
            if b.cancelled:
                exp.append("booking_cancelled")
            elif b.checked_in:
                exp.append("checkin_recorded")
            else:
                exp.append("no_show_released")
            if sorted(names) != sorted(exp):
                errors.append(f"預約與事件不一致 {b.id}: {names}")
    if any(b.via != "form" for b in base.bookings):
        errors.append("基準期出現非表單建立的預約")
    if any(r[4].startswith("nl_") for r in base_rows):
        errors.append("基準期出現 nl_ 事件")
    ctrl = [t for t, a in arms.items() if a == "control"]
    if any(r[4].startswith("nl_") and r[2] in ctrl for r in pilot_rows):
        errors.append("control 組出現 nl_ 事件")
    reqs = [json.loads(r[5])["request_id"] for r in pilot_rows if r[4] == "nl_request_submitted"]
    if len(reqs) != len(set(reqs)):
        errors.append("request_id 重複")
    known = set(reqs)
    for r in pilot_rows:
        p = json.loads(r[5])
        if (r[4].startswith("nl_") or p.get("created_via") == "nl") and p.get("request_id") not in known:
            errors.append(f"{r[4]} 的 request_id 找不到對應的 nl_request_submitted：{r[0]}")
    live = [b for b in base.bookings if b.cancelled is None]
    ghost = sum(b.status == "released" for b in live) / len(live)
    if not 0.15 <= ghost <= 0.20:
        errors.append(f"幽靈預約率 {ghost:.3f} 不在 15–20%")
    return errors


# --------------------------------------------------------------------------- 寫檔
SCHEMA = """
CREATE TABLE _meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE tenants (
  tenant_id TEXT PRIMARY KEY, name TEXT NOT NULL, seats INTEGER NOT NULL,
  plan TEXT NOT NULL CHECK (plan IN ('basic','pro','enterprise')),
  region TEXT NOT NULL CHECK (region IN ('north','central','south')),
  offices TEXT NOT NULL);
CREATE TABLE users (
  user_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id),
  signup_date TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('employee','office_admin','exec_assistant')),
  office_tz TEXT NOT NULL);
CREATE TABLE rooms (
  tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id), room TEXT NOT NULL,
  capacity INTEGER NOT NULL, equipment TEXT NOT NULL, PRIMARY KEY (tenant_id, room));
CREATE TABLE bookings (
  booking_id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(user_id),
  tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id), room TEXT NOT NULL,
  start_ts TEXT NOT NULL, end_ts TEXT NOT NULL, created_ts TEXT NOT NULL,
  created_via TEXT NOT NULL CHECK (created_via IN ('form','nl')),
  status TEXT NOT NULL CHECK (status IN ('confirmed','cancelled','released')),
  checked_in INTEGER NOT NULL CHECK (checked_in IN (0,1)),
  cancelled_ts TEXT,
  has_remote_tz INTEGER NOT NULL CHECK (has_remote_tz IN (0,1)),
  attendees INTEGER NOT NULL);
CREATE TABLE events (
  event_id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, tenant_id TEXT NOT NULL,
  ts TEXT NOT NULL, name TEXT NOT NULL, props TEXT NOT NULL);
CREATE TABLE pilot_assignments (
  tenant_id TEXT PRIMARY KEY REFERENCES tenants(tenant_id),
  arm TEXT NOT NULL CHECK (arm IN ('treatment','control')),
  stratum TEXT NOT NULL, pilot_start TEXT NOT NULL, pilot_end TEXT NOT NULL);
CREATE TABLE pilot_events (
  event_id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, tenant_id TEXT NOT NULL,
  ts TEXT NOT NULL, name TEXT NOT NULL, props TEXT NOT NULL);
CREATE VIEW metric_events AS
  SELECT 'baseline' AS period, 'all' AS arm, e.event_id, e.user_id, e.tenant_id, e.ts, e.name, e.props
  FROM events AS e
  UNION ALL
  SELECT 'pilot' AS period, a.arm, p.event_id, p.user_id, p.tenant_id, p.ts, p.name, p.props
  FROM pilot_events AS p JOIN pilot_assignments AS a ON a.tenant_id = p.tenant_id;
"""
TABLE_ORDER = [("_meta", "key"), ("tenants", "tenant_id"), ("users", "user_id"), ("rooms", "tenant_id, room"),
               ("bookings", "booking_id"), ("events", "event_id"), ("pilot_assignments", "tenant_id"),
               ("pilot_events", "event_id")]


def content_hash(path) -> str:
    """跨環境成立的內容雜湊：每張表依主鍵排序、逐列 JSON 化後取 SHA-256。"""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    h = hashlib.sha256()
    for table, pk in TABLE_ORDER:
        h.update(f"#{table}\n".encode())
        for row in con.execute(f"SELECT * FROM {table} ORDER BY {pk}"):
            h.update((json.dumps(list(row), ensure_ascii=False) + "\n").encode())
    con.close()
    return h.hexdigest()


def build(out: pathlib.Path) -> dict:
    tenants, room_rows, users = build_world()
    by_tid = {t.tid: t for t in tenants}
    # 基準期
    base = Period("base", BASE_START, BASE_END, users)
    base.run()
    if SIGNALS["reschedule"]:
        base.reschedule_pass()
    base.lifecycle(1.0)
    base_rows = base.finalize("s", "B", 1)
    # 試點期
    pr = sub_rng("pilot-assign")
    arms, strata = {}, {}
    for i, (a, b) in enumerate(PILOT_PAIRS, 1):
        tr, ct = (a, b) if a == "T01" or pr.random() < 0.5 else (b, a)
        arms[tr], arms[ct] = "treatment", "control"
        strata[tr] = strata[ct] = f"pair-{i}"
    pilot_users = [u for u in users if u.tenant.tid in arms]
    pilot = Period("pilot", PILOT_START, PILOT_END, pilot_users, arms)
    pilot.run()
    if SIGNALS["reschedule"]:
        pilot.reschedule_pass()
    pilot.lifecycle(1.25 if SIGNALS["jan_season"] else 1.0)
    pilot_rows = pilot.finalize("ps", "PB", base_rows[-1][0] + 1)
    errors = check_invariants(base, base_rows, pilot, pilot_rows, arms)
    if errors:
        for e in errors[:30]:
            print("  ✗", e, file=sys.stderr)
        raise SystemExit(f"{len(errors)} 個不變條件沒過，沒有寫出資料庫")

    meta = [
        ("synthetic_notice", "本資料庫全部是合成資料：由 scripts/gen_events.py 用固定 seed 產生，"
                             "租戶、使用者、會議室、預約與事件都不來自真實系統；公司名稱皆為虛構。"),
        ("generator", "scripts/gen_events.py"),
        ("seed", str(SEED)),
        ("signals_on", ",".join(k for k, v in SIGNALS.items() if v)),
        ("timezone", "所有時間欄位都是台北時間（UTC+8），格式 YYYY-MM-DD HH:MM:SS，不帶時區"),
        ("baseline_window", f"{BASE_START} ~ {BASE_END}（功能上線前，created_via 全是 form）"),
        ("pilot_window", f"{PILOT_START} ~ {PILOT_END}（模擬的未來試點，不是實際發生的資料）"),
        ("pilot_prompt_version", PILOT_PROMPT_VERSION),
        ("pilot_model", PILOT_MODEL),
        ("event_spec", "artifacts/events.md"),
    ]
    tmp = out.with_name(out.name + ".tmp")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO _meta VALUES (?,?)", sorted(meta))
    con.executemany("INSERT INTO tenants VALUES (?,?,?,?,?,?)",
                    [(t.tid, t.name, t.seats, t.plan, t.region, json.dumps(t.offices)) for t in tenants])
    con.executemany("INSERT INTO users VALUES (?,?,?,?,?)",
                    [(u.uid, u.tenant.tid, u.signup.isoformat(), u.role, u.tz) for u in users])
    con.executemany("INSERT INTO rooms VALUES (?,?,?,?)", sorted(room_rows))
    con.executemany("INSERT INTO bookings VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", sorted(
        (b.id, b.user.uid, b.tenant.tid, b.room, fmt(b.start), fmt(b.end), fmt(b.created), b.via, b.status,
         b.checked_in, fmt(b.cancelled) if b.cancelled else None, int(b.remote), b.attendees) for b in base.bookings))
    con.executemany("INSERT INTO events VALUES (?,?,?,?,?,?)", base_rows)
    con.executemany("INSERT INTO pilot_assignments VALUES (?,?,?,?,?)", sorted(
        (tid, arm, strata[tid], PILOT_START.isoformat(), PILOT_END.isoformat()) for tid, arm in arms.items()))
    con.executemany("INSERT INTO pilot_events VALUES (?,?,?,?,?,?)", pilot_rows)
    con.commit()
    con.execute("VACUUM")
    con.close()
    os.replace(tmp, out)
    counts = {"tenants": len(tenants), "users": len(users), "rooms": len(room_rows), "bookings": len(base.bookings),
              "events": len(base_rows), "pilot_assignments": len(arms), "pilot_events": len(pilot_rows)}
    return counts


def main() -> int:
    global SEED
    ap = argparse.ArgumentParser(description="產生合成的產品事件資料庫 data/events.db")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--off", default="", help="逗號分隔，關掉這些訊號：" + ",".join(SIGNALS))
    ap.add_argument("--verify", action="store_true", help="在暫存目錄重建，核對內容雜湊與 --out 的檔案相同")
    a = ap.parse_args()
    SEED = a.seed
    for name in filter(None, a.off.split(",")):
        if name not in SIGNALS:
            ap.error(f"沒有這個訊號：{name}")
        SIGNALS[name] = False
    out = pathlib.Path(a.out).resolve()
    if a.verify:
        if not out.exists():
            ap.error(f"{out} 不存在，先不加 --verify 產生一次")
        with tempfile.TemporaryDirectory() as d:
            fresh = pathlib.Path(d) / "events.db"
            build(fresh)
            h_new, h_old = content_hash(fresh), content_hash(out)
            same_bytes = fresh.read_bytes() == out.read_bytes()
        print(json.dumps({"content_sha256_existing": h_old, "content_sha256_rebuilt": h_new,
                          "content_identical": h_new == h_old, "bytes_identical": same_bytes,
                          "sqlite": sqlite3.sqlite_version}, ensure_ascii=False, indent=1))
        return 0 if h_new == h_old else 1
    out.parent.mkdir(parents=True, exist_ok=True)
    counts = build(out)
    print(json.dumps({"out": str(out), "seed": SEED, "signals_off": [k for k, v in SIGNALS.items() if not v],
                      "rows": counts, "bytes": out.stat().st_size, "content_sha256": content_hash(out),
                      "sqlite": sqlite3.sqlite_version}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
