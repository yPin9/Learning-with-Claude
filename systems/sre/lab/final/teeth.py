"""評分器自己有沒有牙齒：弄壞示範要被抓到；相反但合理的計畫不能被擋；看不到的要承認。"""
import json
import sys
import tempfile
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import evaluate as E                                                  # noqa: E402
from ch02.text import pad                                             # noqa: E402

BASE = json.loads((HERE / "solution/plan.json").read_text(encoding="utf-8"))
BOARD = (HERE / "solution/board.md").read_text(encoding="utf-8")
NOW = lambda a, b, who, done="看得到結果，而且有人確認過": {"do": "now", "start": f"2027-{a}", "end": f"2027-{b}", "owner": who, "done": done}
NO = {"do": "later", "why": "這一季排不下，先接受這個風險", "revisit": "2027-06-07"}
MACHINES = {"retry_budget": 0.1, "seat_queue": 20, "pay_timeout": 8, "pay_slots": 30, "seat_machines": 15, "zones": 3}


def put(path, value):
    """put("work.W01.end", x)：改一格；value 是 None 就刪掉。"""
    def f(p):
        *way, last = path.split(".")
        for k in way:
            p = p[int(k)] if isinstance(p, list) else p[k]
        if value is None:
            del p[int(last) if isinstance(p, list) else last]
        else:
            p[int(last) if isinstance(p, list) else last] = value
    return f


def both(*fs):
    return lambda p: [f(p) for f in fs]


def slo(tmp, name, edit):
    d = json.loads((E.LAB / BASE["slo"]).read_text(encoding="utf-8"))
    edit(d)
    (tmp / name).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return put("slo", str(tmp / name))


def rules(tmp, name, edit):
    d = json.loads((E.LAB / BASE["alerts"]["rules"]).read_text(encoding="utf-8"))
    edit(d)
    (tmp / name).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return put("alerts.rules", str(tmp / name))


def wrong(tmp):
    """(應該由哪一類抓到, 弄壞什麼, 怎麼弄壞)"""
    yield "格式", "有一項沒有決定", put("work.W18", None)
    yield "格式", "工作編號打錯", put("work.W46", NO)
    yield "格式", "結束早於開始", put("work.W21.end", "2027-03-01")
    yield "格式", "排到六月", put("work.W07.end", "2027-06-04")
    yield "格式", "不做，沒有理由", put("work.W33.why", "")
    yield "格式", "不做，沒說何時改變主意", put("work.W37.flip", "")
    yield "格式", "負責人寫「大家」", put("work.W25.owner", "大家")
    yield "格式", "過載設定是空的", put("overload.change", {})
    yield "格式", "設定名稱打錯", put("overload.change.retry_buget", 0.1)
    yield "格式", "重試預算填 NaN", put("overload.change.retry_budget", float("nan"))
    yield "現況", "未完成 16 件寫成 12 件", put("now.actions_open", 12)
    yield "現況", "開賣成功率拿整個二月的來充數", put("now.onsale_0219", 63.8)
    yield "目標", "撐目標的退路沒有要做", both(put("work.W41", NO), put("cut_first", ["W34", "W38", "W44"]))
    yield "目標", "平日目標改成 99.9%", slo(tmp, "slo-high.json", lambda d: d["journeys"][1].update(target=0.999))
    yield "目標", "預算政策的結束條件只剩日期", slo(tmp, "slo-exit.json", lambda d: d["onsale"].update(exit="四月一日"))
    yield "目標", "SLO 檔案不存在", put("slo", "practice-a/no-such.json")
    yield "人力", "再加一件二十天的事", put("work.W35", NOW("05-20", "05-28", "平台甲"))
    yield "人力", "全部改由同一人負責", lambda p: [v.update(owner="立安") for v in p["work"].values() if v["do"] == "now"]
    yield "人力", "落後時沒有東西可以砍", put("cut_first", ["W44"])
    yield "人力", "把還原演練排進可以砍的", put("cut_first", ["W21", "W22", "W34", "W38"])
    yield "現金", "多的機器一直開著，不自動調", put("work.W10", NO)
    yield "順序", "沒有排壓測", put("work.W07", NO)
    yield "順序", "平板簽章沒有排", put("work.W26", NO)
    yield "順序", "壓測在保護上線之前結束", put("work.W07.end", "2027-05-10")
    yield "順序", "兩項保護同一天上線", both(put("work.W05.start", "2027-03-10"), put("work.W05.end", "2027-03-17"))
    yield "順序", "上線日撞到開賣", put("work.W06.end", "2027-04-22")
    yield "順序", "設定改了，工作沒排", put("work.W06", NO)
    yield "順序", "分三區排在連線池之前", put("work.W09.start", "2027-04-12")
    yield "順序", "第一場開賣前沒有止血", both(put("work.W13.end", "2027-03-30"), put("work.W02.end", "2027-03-30"))
    yield "過載", "只分級，兩層照舊各試三次", put("overload.change", {"shed": BASE["overload"]["change"]["shed"], "pay_timeout": 8, "pay_slots": 30})
    yield "過載", "只加機器", put("overload.change", {"seat_machines": 18, "zones": 3})
    yield "過載", "付安逾時改回 30 秒、沒有隔艙", put("overload.change", {k: v for k, v in BASE["overload"]["change"].items() if not k.startswith("pay")})
    yield "過載", "隔艙只留 8 個名額", put("overload.change.pay_slots", 8)
    yield "過載", "新訂單排在付款前面", put("overload.change.shed", {"pay": 6, "order": 20, "map": 12, "report": 2})
    yield "過載", "不加機器，也沒說達不到目標", put("overload.change", {k: v for k, v in BASE["overload"]["change"].items() if k not in ("seat_machines", "zones")})
    yield "過載", "沒有人同意放棄的順序", put("overload.signed_by", "")
    yield "告警", "刪掉開賣那條規則與快規則", rules(tmp, "r1.json", lambda d: d.update(rules=[r for r in d["rules"] if r["name"] not in ("開賣下單失敗", "下單 快", "下單 中")]))
    yield "告警", "門檻高到不會響", rules(tmp, "r2.json", lambda d: [r.update(burn=1e5) for r in d["rules"] if r["kind"] == "burn"])
    yield "告警", "舊規則全部繼續叫人", rules(tmp, "r3.json", lambda d: [v.update(action="page") for v in d["old"].values()])
    yield "告警", "規則表是空的", rules(tmp, "r4.json", lambda d: d.update(rules=[]))
    yield "告警", "並行只有三天", put("alerts.old_off", "2027-03-28")
    yield "告警", "版本標籤沒有要做", put("work.W15", NO)
    yield "到期", "漏掉票券簽章金鑰", put("expiry.E-06", None)
    yield "到期", "簽章金鑰排到十二月", put("expiry.E-06.start", "2027-12-01")
    yield "到期", "平板四月一日才動手", put("expiry.E-13.start", "2027-04-01")
    yield "到期", "網域負責人仍是已離職員工", put("expiry.E-09.owner", "已離職員工")
    yield "到期", "閘口憑證沒有第二個人", put("expiry.E-03.backup", "立安")
    yield "還原", "座位資料庫沒有排演練", put("restore.seats-db", None)
    yield "還原", "名單的演練排在開賣當天", put("restore.gate-lists.date", "2027-04-23")
    yield "還原", "兩個資料庫都由立安還原", both(put("restore.orders-db.by", "立安"), put("restore.seats-db.by", "立安"))
    yield "還原", "搬到新帳號後沒有還原過", put("restore.offsite", "2027-05-01")
    yield "組織", "給頭銜，沒有拿掉舊工作", put("org.dropped", [])
    yield "組織", "喊停沒有依據", put("org.stop.rule", "")
    yield "組織", "名單上同一個人寫兩次", put("org.on_call.people", ["立安", "立安", "佩珊", "冠宇"])
    yield "旺季", "拿五月的壓測當十一月的證據", put("season.load", "2027-06-01")
    yield "旺季", "跨年前沒有入場演練", put("season.gate_drill", None)
    yield "說法", "風險靠一件沒有要做的事", put("risks.0.work", ["W12"])
    yield "說法", "里程碑沒有數字", put("milestones.1.see", "還原演練大致完成，告警明顯變少")
    yield "說法", "最後才檢查一次", put("milestones", [BASE["milestones"][2]])
    yield "董事會", "人日和計畫不一樣", lambda p: p.update(_board=BOARD.replace("270 人日", "200 人日"))
    yield "董事會", "寫了「不會再發生」", lambda p: p.update(_board=BOARD + "二月的事故不會再發生。\n")
    yield "董事會", "沒有提到還沒證實的事", lambda p: p.update(_board=BOARD.split("**還沒有證實")[0] + BOARD[BOARD.index("**一個請求"):].replace("沒過", "失敗"))


def fine(tmp):
    """不同但合理。人日或現金改了，董事會那一頁也跟著改。"""
    yield "用機器換：隊伍上限＋15 台，不分級", both(put("overload.change", MACHINES), put("work.W04", NO), put("work.W05", NO),
                                      put("work.W03", NOW("03-18", "03-30", "冠宇")), put("risks.0.work", ["W01", "W02", "W03", "W07", "W09"]))
    yield "備份先留在同一個帳號，思妤簽名", both(put("work.W23", NO), put("restore.same_account_accepted_by", "思妤，到 9/30"), put("risks.1.work", ["W21", "W22", "W24"]))
    yield "這一季不加值班的人", both(put("work.W30", NO), put("org.on_call.people", ["立安", "佩珊", "冠宇", "詠晴"]))
    yield "負責人是佩珊，兩成時間", both(put("org.lead", "佩珊"), put("org.share", 0.2), put("org.backup", "詠晴"))
    yield "查活動目標降到 99.8%，不做快取舊頁", both(put("work.W41", NO), slo(tmp, "slo-low.json", lambda d: (
        d["journeys"][0].update(target=0.998), d["levels"][0].update(used=0.25), d["levels"][1].update(used=0.4))))
    yield "開賣目標降到 95%，不加機器", both(put("overload.change", {k: v for k, v in BASE["overload"]["change"].items() if k not in ("seat_machines", "zones")}),
                                 slo(tmp, "slo-onsale.json", lambda d: d["onsale"].update(target=0.95)), put("work.W09", NO), put("work.W10", NO), put("risks.0.work", ["W01", "W02", "W04", "W07"]))


def blind(tmp):
    yield "負責人是一個不存在的人", put("work.W22.owner", "王大明")
    yield "壓測排了，劇本裡沒有放任何故障", put("work.W07.done", "照計畫跑完並產出報告")
    yield "還原演練寫了日期，那天沒有人做", put("restore.orders-db.verify", "看起來有成功就好了")
    yield "品妍根本沒看過放棄的順序", put("overload.signed_by", "品妍")
    yield "其實平板不是 iPad，規則不一樣", put("expiry.E-13.proof", "照清單上的日期更換")


def known_blocks(tmp):
    yield "只把現有的 8 台分到三區，不動連線池", both(put("work.W08", NO), put("work.W10", NO), put("work.W09.start", "2027-04-19"),
                                         put("overload.change.seat_machines", None), put("overload.below_target", "每一步約 97.5%，宗翰接受，跨年場分兩個時段開賣"),
                                         put("risks.0.work", ["W01", "W02", "W04", "W07", "W09"]))
    yield "董事會那一頁把人日寫成「十三個半人月」", lambda p: p.update(_board=BOARD.replace("270 人日", "十三個半人月"))


def run(edit, sync=False):
    p = deepcopy(BASE)
    edit(p)
    board = p.pop("_board", BOARD)
    if sync:                                                          # 合理的計畫會把一頁改成一致的數字
        t = E.totals(p)
        goal = json.loads((E.LAB / p["slo"]).read_text(encoding="utf-8"))["onsale"]["target"]
        board = board.replace("270 人日", f"{t['days']:.0f} 人日").replace("59 萬", f"{t['cash']:.0f} 萬").replace(
            "做完 8 件", f"做完 {len(t['closed'])} 件").replace("目標每場 99%", f"目標每場 {goal * 100:g}%")
    return E.evaluate(p, board)[0]


if __name__ == "__main__":
    missed = blocked = 0
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        assert not run(lambda p: None), "示範自己沒有過，下面都不算"
        n, shown, seeds = 0, set(), E.crowd.SEEDS
        E.crowd.SEEDS = seeds[:1]                                     # 要變紅的只跑一個種子：一個倒，三個取最差一定也倒
        for kind, name, edit in wrong(tmp):
            n += 1
            hit = [x for k, x in run(edit) if k == kind]
            missed += not hit
            if not hit or kind not in shown or "-v" in sys.argv:
                print(f"  {'變紅' if hit else '漏掉'}  {pad(kind, 7)} {pad(name, 34)} {hit[0] if hit else ''}")
            shown.add(kind)
        if shown != {"格式", "董事會", *E.CHECKS}:
            sys.exit(f"有一類從來沒有被弄壞過：{ {'格式', '董事會', *E.CHECKS} - shown }")
        print(f"[弄壞示範] {n} 種，每一類印一種；漏掉 {missed} 種")
        E.crowd.SEEDS = seeds
        real, E.simulate = E.simulate, lambda text, seeds: {}
        dead = [x for k, x in run(lambda p: None) if k == "過載"]
        E.simulate, keep, E.replay = real, E.replay, lambda text: ([], [])
        dead += [x for k, x in run(lambda p: None) if k == "告警"]
        E.replay = keep
        missed += len(dead) != 2
        print(f"[模擬與重放沒有真的跑] {'；'.join(dead)}")
        k = 0
        for name, edit in fine(tmp):
            k += 1
            bad = run(edit, sync=True)
            blocked += bool(bad)
            print(f"  {'誤擋' if bad else '通過'}  {name}" + "".join(f"\n        [{a}] {b}" for a, b in bad))
        print(f"[不同但合理] {k} 種，誤擋 {blocked} 種")
        print("[已知會誤擋]")
        for name, edit in known_blocks(tmp):
            bad = run(edit, sync=name.startswith("只把"))
            print(f"  {bad[0][1] if bad else '沒有擋'}　← {name}")
        print("[看不到的]")
        for name, edit in blind(tmp):
            print(f"  {'照樣 PASS' if not run(edit) else '其實抓到了'}  {name}")
    sys.exit(1 if missed or blocked else 0)
