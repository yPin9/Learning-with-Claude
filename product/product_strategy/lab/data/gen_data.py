"""產生「晴班」案例的全部合成資料。固定種子，重跑會得到一模一樣的檔案。
用法：uv run python data/gen_data.py [輸出目錄]（預設就是 data/）
公司、客戶與數字都是虛構的；埋了哪些陷阱寫在 answers/traps.md。"""
import csv, sys
from pathlib import Path
import numpy as np

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
OUT.mkdir(parents=True, exist_ok=True)
MONTHS = [f"{y}-{m:02d}" for y in (2024, 2025, 2026) for m in range(1, 13)]
N = len(MONTHS)
LIST = {"入門": 890, "標準": 1490, "連鎖": 1200}      # 每店每月牌價
ATT = 300                                              # 出勤加購，每店每月
ATT_FROM = MONTHS.index("2025-04")
AI_FROM = MONTHS.index("2026-07")
FUND, FUND_M = 35_000_000, "2025-01"                    # 募資入帳
PROMO = {MONTHS.index(m) for m in ("2026-03", "2026-04", "2026-05")}


def rng(k):  # 每個檔案用自己的亂數流：改一個檔案不會牽動其他檔案
    return np.random.default_rng([20270104, k])


def write(name, header, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(header); w.writerows(rows)


# ---------- 客戶與 MRR 事件 ----------
G = {  # 群組: 店數、行業、月流失率均值、異質性 a、年繳比例、通路機率、出勤加購
    "單店餐飲": dict(ind="餐飲", h=.062, a=1.6, yr=.08, ch=[.80, .00, .10, .10], att=.08),
    "單店零售": dict(ind="零售", h=.048, a=1.6, yr=.10, ch=[.78, .00, .12, .10], att=.10),
    "單店其他": dict(ind="其他", h=.050, a=1.6, yr=.10, ch=[.80, .00, .08, .12], att=.10),
    "診所": dict(ind="診所", h=.0065, a=1.8, yr=.45, ch=[.34, .02, .14, .50], att=.30),
    "多店": dict(ind=None, h=.024, a=1.5, yr=.30, ch=[.42, .14, .28, .16], att=.22),
    "連鎖": dict(ind=None, h=.0055, a=1.5, yr=.85, ch=[.00, .78, .14, .08], att=.35),
}
CH = ["自助", "業務", "夥伴", "轉介"]


def monthly_new(i):
    base = 22 + i * .85
    mix = {"單店餐飲": .50, "單店零售": .16, "單店其他": .10, "診所": .055 + .0009 * i, "多店": .125}
    d = {g: base * p for g, p in mix.items()}
    d["連鎖"] = 1.1 + i * .055
    if i in PROMO:
        d["促銷"] = 78
    return d


def make_customers():
    r = rng(1); cust, ev, cid = [], [], 0
    global ATT_MRR; ATT_MRR = np.zeros(N)                     # 出勤加購的 MRR，產品損益要用
    for i, m in enumerate(MONTHS):
        for g0, lam in monthly_new(i).items():
            for _ in range(r.poisson(lam)):
                cid += 1
                promo = g0 == "促銷"
                g = "單店餐飲" if promo else g0
                p = G[g]
                ind = p["ind"] or r.choice(["餐飲", "零售", "其他"], p=[.62, .28, .10])
                stores = {"連鎖": lambda: int(min(48, 5 + r.geometric(.13))), "多店": lambda: int(r.integers(2, 5)),
                          "診所": lambda: int(r.choice([1, 2, 3], p=[.8, .15, .05]))}.get(g, lambda: 1)()
                staff = int(max(3, r.normal({"診所": 11, "單店餐飲": 9, "連鎖": 14}.get(g, 8), 3) * stores))
                ch = "自助" if promo else str(r.choice(CH, p=p["ch"]))
                plan = "連鎖" if g == "連鎖" else str(r.choice(["入門", "標準"], p={"診所": [.12, .88], "多店": [.30, .70]}.get(g, [.64, .36])))
                disc = 0.0
                if ch == "業務":
                    disc = float(r.choice([0, .1, .2, .3], p=[.25, .35, .28, .12]))
                    if int(m[-2:]) % 3 == 0: disc = min(.4, disc + .1)     # 季末再讓一成
                annual = (not promo) and r.random() < p["yr"]
                att = i >= ATT_FROM and r.random() < p["att"]
                unit = LIST[plan] * (1 - disc)
                mrr = stores * (unit + (ATT if att else 0))
                first = mrr * .5 if promo else mrr
                ev.append([cid, m, "new", round(first), "開年半價" if promo else ""])
                cur, s = first, stores
                if att: ATT_MRR[i] += s * ATT
                hz = r.beta(p["a"], p["a"] * (1 - p["h"]) / p["h"]) * (1.25 if promo else 1)
                churn, pos = "", ""
                for j in range(i + 1, N):
                    age, mm = j - i, MONTHS[j]
                    if annual: gone = age % 12 == 0 and r.random() < 1 - (1 - hz) ** 12
                    else: gone = r.random() < hz
                    if promo and age == 3:
                        if r.random() < .36: gone = True
                        elif not gone:
                            ev.append([cid, mm, "expansion", round(mrr - cur), "優惠到期"]); cur = mrr
                    if gone:
                        ev.append([cid, mm, "churn", -round(cur), ""]); churn = mm; break
                    if not pos and r.random() < .035: pos = mm
                    if not att and j >= ATT_FROM and r.random() < p["att"] * .03:
                        att = True; d = s * ATT; ev.append([cid, mm, "expansion", round(d), "加購出勤"]); cur += d
                    up, dn = {"連鎖": (.17, .014), "多店": (.03, .010), "診所": (.006, .001)}.get(g, (.003, 0))
                    per = unit + (ATT if att else 0)
                    if r.random() < up:
                        k = 1 + (int(r.poisson(1.3)) if g == "連鎖" else 0); s += k; ev.append([cid, mm, "expansion", round(k * per), "加店"]); cur += k * per
                    elif s > 1 and r.random() < dn:
                        s -= 1; ev.append([cid, mm, "contraction", -round(per), "減店"]); cur -= per
                    if att: ATT_MRR[j] += s * ATT
                why = ""
                if churn:
                    w = {"單店餐飲": [.30, .27, .22, .06, .15], "診所": [.08, .25, .15, .25, .27]}.get(g, [.12, .28, .25, .15, .20])
                    if promo: w = [.10, .45, .25, .03, .17]
                    why = str(r.choice(["歇業", "太貴", "沒在用", "換別家", "未填"], p=w))
                cust.append([cid, m, churn, ind, stores, staff, ch, plan, round(disc, 2), "年繳" if annual else "月繳",
                             int(promo), pos, why])
    ev.sort(key=lambda x: (x[1], x[0]))
    write("customers.csv", "customer_id,start_month,churn_month,industry,stores,staff,channel,plan,discount,billing,promo,pos_connected_month,churn_reason".split(","), cust)
    write("mrr_events.csv", "customer_id,month,type,mrr_delta,cause".split(","), ev)
    return cust, ev


# ---------- 使用狀況 ----------
def make_usage(cust):
    r = rng(2); rows = []
    for c in cust:
        cid, st, en, ind, stores = c[0], MONTHS.index(c[1]), (MONTHS.index(c[2]) if c[2] else N), c[3], c[4]
        life = (MONTHS.index(c[2]) - st) if c[2] else 99
        # 前 30 天有沒有養成「發布班表、員工打開看」的習慣，和之後待多久相關
        hab = np.clip(r.beta(5, 2) - (.38 if life < 6 else .15 if life < 12 else 0) + (.10 if ind == "診所" else 0), .02, .98)
        for j in range(st, en):
            left = en - j if c[2] else 99
            q = hab * (.45 if left == 1 else .75 if left == 2 else 1)
            weeks = int(r.binomial(4, q))
            seen = float(np.clip(r.normal(.35 + .55 * hab, .10), 0, 1)) if weeks else 0.0
            rows.append([cid, MONTHS[j], weeks, round(seen, 2), int(r.binomial(40, .35 + .5 * hab))])
    write("usage_monthly.csv", "customer_id,month,weeks_published,staff_seen_rate,manager_logins".split(","), rows)


# ---------- 獲客支出 ----------
def make_spend():
    r = rng(3); rows = []
    for i, m in enumerate(MONTHS):
        promo = 260_000 if i in PROMO else 0
        reps = 2 + (i >= 10) + (i >= 20)
        a = lambda x, s=.06: int(round(x * r.normal(1, s), -2))
        rows += [[m, "自助", "廣告", a(120_000 + 4_200 * i) + promo], [m, "自助", "行銷人員薪資", 75_000 * (1 + (i >= 14))],
                 [m, "業務", "業務人員薪資", reps * 88_000], [m, "業務", "業務獎金", a(22_000 + 1_500 * i, .15)],
                 [m, "業務", "導入人員薪資", 65_000 * (1 + (i >= 16))], [m, "業務", "展覽與差旅", a(24_000, .3)],
                 [m, "夥伴", "夥伴分潤與活動", a(28_000 + 900 * i)], [m, "轉介", "推薦獎勵", a(9_000 + 500 * i)]]
    write("acquisition_spend.csv", "month,channel,item,amount".split(","), rows)


# ---------- 連鎖商機的輸贏 ----------
def make_deals(cust):
    r = rng(4); rows = []; oid = 0
    won = [c for c in cust if c[6] == "業務" and c[4] >= 5 and c[1] >= "2025-01"]
    def back(m, k): return MONTHS[max(0, MONTHS.index(m) - k)]
    biz = ["價格太高", "功能不足", "時機未到", "輸給競品"]
    truth = {"沒有決定": (["沿用試算表和群組就好", "沒有人負責導入", "擔心店長不用", "預算真的不夠"], [.30, .34, .26, .10]),
             "輸給競品": (["薪資整合", "對方原本就是人資系統", "價格", "服務據點"], [.36, .34, .18, .12])}
    pool = [("贏", c) for c in won] + [("沒有決定", None)] * int(len(won) * 1.75) + [("輸給競品", None)] * int(len(won) * .72)
    r.shuffle(pool)
    for res, c in pool:
        oid += 1
        close = c[1] if c else MONTHS[int(r.integers(12, N))]
        cyc = int(np.clip(r.normal(4 if res == "贏" else 7 if res == "沒有決定" else 5, 1.5), 1, 12))
        st = c[4] if c else int(min(60, 5 + r.geometric(.09)))
        says = "" if res == "贏" else str(r.choice(biz, p=[.58, .16, .20, .06] if res == "沒有決定" else [.52, .18, .02, .28]))
        called = res != "贏" and r.random() < .34
        why = str(r.choice(truth[res][0], p=truth[res][1])) if called else ""
        rival = str(r.choice(["人資套裝甲", "排班工具乙", "POS 內建丙"], p=[.5, .3, .2])) if res == "輸給競品" else ""
        rows.append([f"D{oid:03d}", back(close, cyc), close, st, res, c[0] if c else "", rival, says, int(called), why])
    for k in range(17):
        oid += 1; rows.append([f"D{oid:03d}", MONTHS[int(r.integers(N - 9, N))], "", int(min(60, 5 + r.geometric(.09))), "進行中", "", "", "", 0, ""])
    write("deals.csv", "deal_id,open_month,close_month,stores,result,customer_id,competitor,reason_by_sales,interviewed,reason_by_customer".split(","), rows)


# ---------- 價格研究：四個價格問題（每店每月） ----------
def make_psm():
    r = rng(5); rows = []; rid = 0
    grp = {"單店": (118, 700, .24, .62), "診所": (52, 1650, .20, .70), "多店": (46, 1150, .24, .62), "連鎖": (34, 1050, .22, .55)}
    for g, (n, mid, sd, cust_p) in grp.items():
        for _ in range(n):
            rid += 1; is_c = int(r.random() < cust_p)
            c = mid * np.exp(r.normal(0, sd))
            if is_c: c = .6 * c + .4 * {"單店": 890, "診所": 1490, "多店": 1490, "連鎖": 1080}[g]   # 現有客戶被現在的價格錨住
            v = [c * r.uniform(.42, .60), c * r.uniform(.72, .90), c * r.uniform(1.12, 1.35), c * r.uniform(1.45, 1.95)]
            v = [int(round(x, -1)) for x in v]
            if r.random() < .11: v[1], v[2] = v[2], v[1]                       # 順序矛盾的答卷
            lo = int(np.clip(round(r.normal(4.0, .8)), 1, 5)); hi = int(np.clip(round(r.normal(2.6, .9)), 1, 5))
            rows.append([f"R{rid:03d}", g, is_c, *v, lo, max(1, min(hi, lo))])
    write("price_survey.csv", "rid,segment,is_customer,too_cheap,cheap,expensive,too_expensive,buy_at_cheap,buy_at_expensive".split(","), rows)


# ---------- 聯合分析：每題三個方案加「都不要」 ----------
CBC = {"price": [690, 990, 1390, 1890], "sched": ["手動", "範本", "AI 草稿"], "att": ["無", "有"], "support": ["線上", "專人導入"]}
UT = {"省錢": dict(price=-.0042, sched=[0, .55, .60], att=[0, .35], support=[0, .10], none=-2.9, per=[("單店", 88), ("多店", 20)]),
      "省事": dict(price=-.0013, sched=[0, .70, 1.25], att=[0, .75], support=[0, .85], none=-1.1, per=[("診所", 44), ("連鎖", 28), ("多店", 20)])}


def make_cbc():
    r = rng(6); rows = []; rid = 0
    for u in UT.values():
        for seg, n in u["per"]:
            for _ in range(n):
                rid += 1; k = r.normal(1, .18)
                for t in range(8):
                    alts = [[int(r.integers(4)), int(r.integers(3)), int(r.integers(2)), int(r.integers(2))] for _ in range(3)]
                    v = [k * (u["price"] * CBC["price"][a] + u["sched"][b] + u["att"][c] + u["support"][d]) for a, b, c, d in alts] + [k * u["none"]]
                    ch = int(np.argmax(np.array(v) + r.gumbel(size=4)))
                    row = [f"Q{rid:03d}", seg, t + 1]
                    for a, b, c, d in alts: row += [CBC["price"][a], CBC["sched"][b], CBC["att"][c], CBC["support"][d]]
                    rows.append(row + [ch + 1 if ch < 3 else 0])
    h = ["rid", "segment", "task"] + [f"{x}{i}" for i in (1, 2, 3) for x in ("price", "sched", "att", "support")] + ["choice"]
    write("conjoint.csv", h, rows)


# ---------- 產品市場契合問卷 ----------
def make_pmf():
    r = rng(7); rows = []; k = 0
    for g, n, p in [("單店", 104, [.25, .45, .30]), ("診所", 38, [.58, .31, .11]), ("多店", 34, [.36, .42, .22]), ("連鎖", 21, [.48, .38, .14])]:
        for _ in range(n):
            k += 1; a = str(r.choice(["非常失望", "有點失望", "不會失望"], p=p))
            alt = str(r.choice(["LINE 群組", "試算表", "紙本", "別的系統", "不知道"], p=[.42, .27, .13, .08, .10]))
            rows.append([f"S{k:03d}", g, str(r.choice(["老闆", "店長", "總部"], p=[.7, .3, 0] if g in ("單店", "診所") else [.3, .4, .3])), a, alt])
    write("pmf_survey.csv", "sid,segment,role,if_gone,would_use_instead".split(","), rows)


# ---------- AI 排班助理用量 ----------
def make_ai(cust):
    r = rng(8); rows = []
    act = [c for c in cust if not c[2] or c[2] > "2026-07"]
    for c in act:
        chain, clinic = c[4] >= 5, c[3] == "診所"
        if r.random() > (.72 if chain else .30 if clinic else .24): continue
        scale = np.exp(r.normal(np.log(9 if not chain else 27 * c[4] ** 1.05), 1.0))
        t0 = AI_FROM + int(r.integers(0, 4))
        end = MONTHS.index(c[2]) if c[2] else N
        for j in range(max(t0, MONTHS.index(c[1])), end):
            req = int(r.poisson(scale * r.lognormal(0, .25)))
            if not req: continue
            tin = int(req * r.normal(5200 if not chain else 11500, 500)); tout = int(req * r.normal(1500 if not chain else 3200, 150))
            rows.append([c[0], MONTHS[j], req, max(tin, 0), max(tout, 0), int(r.binomial(req, .46 if chain else .58))])
    write("ai_usage.csv", "customer_id,month,requests,input_tokens,output_tokens,drafts_accepted".split(","), rows)


# ---------- 出勤加購上線後的每週使用 ----------
def make_launch():
    r = rng(9); rows = []
    for wk in range(26):
        new = int(r.poisson(34 * np.exp(-wk / 9) + 8))
        beta = wk < 2
        for k in range(26 - wk):
            p = (.93 if beta else .62 - .006 * wk) * (.985 if beta else .93) ** k + (0 if beta else .06)
            rows.append([wk + 1, "試用名單" if beta else "一般", k, new, new if k == 0 else int(r.binomial(new, min(1, p)))])
    write("launch_attendance.csv", "start_week,source,weeks_since,started,active_stores".split(","), rows)


# ---------- 日本試行 ----------
def make_japan():
    r = rng(10); rows = []
    for k in range(14):
        tw = k < 9; st = int(r.integers(2, 9)) if tw else int(r.integers(1, 4))
        rows.append([f"J{k + 1:02d}", "台灣總部介紹" if tw else "展覽", "台灣" if tw else "日本", st, st * 1200, int(r.choice([1, 0], p=[.95, .05] if tw else [.35, .65])),
                     "無" if tw else str(["36 協定時數提醒", "日文客服", "薪資系統串接", "請款書付款", "36 協定時數提醒"][k - 9])])
    write("japan_pilot.csv", "pilot_id,source,hq_country,stores,mrr,active_after_6m,blocker".split(","), rows)


# ---------- 投資選項、路線圖、承諾、市場檔、產品損益、公司財務 ----------
def make_static(cust, ev):
    lv = {}
    for cid, m, t, d, cause in ev: lv[cid] = lv.get(cid, 0) + d
    big = sorted([c[0] for c in cust if not c[2] and c[6] == "業務" and c[4] >= 5], key=lambda k: -lv[k])
    A = [big[k] for k in (1, 4, 7, 11, 2)]                       # 五個有承諾的連鎖客戶
    write("bets.csv", "bet_id,name,bucket,cost_low,cost_high,months_to_signal,p_low,p_high,annual_gm_low,annual_gm_high,reversible,needs,note".split(","), [
        ["B1", "單店自助：重做上手流程", "核心", 160, 260, 3, .35, .60, 120, 360, "可", "", "單位萬元；上限假設流失真的能降兩成"],
        ["B2", "連鎖：薪資系統串接", "核心", 280, 460, 6, .45, .70, 240, 700, "難", "", "七筆承諾裡有三筆要這個"],
        ["B3", "連鎖：再請兩位業務", "核心", 300, 380, 9, .35, .60, 180, 720, "可", "", "新人要半年才有產出"],
        ["B4", "診所專用版", "相鄰", 180, 340, 5, .30, .60, 150, 520, "可", "", "目前只有不到兩百家，續約好但沒有主動賣過"],
        ["B5", "AI 排班助理正式收費", "相鄰", 120, 240, 4, .30, .55, 60, 420, "可", "", "少數客戶吃掉大半成本"],
        ["B6", "日本市場", "新市場", 600, 1100, 12, .10, .30, 0, 1500, "難", "B2", "14 家試行，9 家總部在台灣"],
        ["B7", "POS 夥伴平台", "相鄰", 240, 420, 9, .20, .45, 80, 600, "難", "", "有串接的客戶流失較低，因果未知"],
        ["B8", "徵才：繼續投入", "新市場", 260, 320, 6, .05, .20, 0, 200, "可", "", "上線兩年半"],
        ["B9", "徵才：下架", "停止", 30, 60, 3, .85, .95, 100, 200, "難", "", "收益來自釋出的人力"]])
    write("roadmap.csv", "item_id,title,kind,segment,weeks_low,weeks_mid,weeks_high,evidence,asked_by".split(","), [
        ["RM-01", "薪資系統串接（第一家）", "承諾", "連鎖", 12, 18, 30, "三筆合約附約；輸單訪談 5 次提到", "業務主管"],
        ["RM-02", "多店班表總覽", "承諾", "連鎖", 6, 9, 14, "C-02 合約附約", "業務主管"],
        ["RM-03", "工時上限提醒", "承諾", "連鎖", 4, 6, 9, "C-03、C-05 書面答應", "業務主管"],
        ["RM-04", "單店上手流程重做", "機會", "單店", 6, 10, 16, "前 30 天沒發布班表的客戶流失高", "產品"],
        ["RM-05", "診所班別範本", "機會", "診所", 3, 4, 7, "V05、V06 訪談；流失低", "客戶成功"],
        ["RM-06", "診所跨院區支援班", "機會", "診所", 5, 8, 13, "一位客戶要求", "客戶成功"],
        ["RM-07", "AI 助理用量上限", "維運", "全部", 2, 3, 5, "成本集中在少數客戶", "財務主管"],
        ["RM-08", "AI 助理第二版模型", "探索", "全部", 5, 9, 18, "草稿接受率約一半", "工程主管"],
        ["RM-09", "日文介面與日期格式", "承諾", "日本", 6, 9, 15, "C-06 口頭答應", "執行長"],
        ["RM-10", "POS 串接第二家", "機會", "多店", 5, 8, 12, "夥伴要求", "夥伴經理"],
        ["RM-11", "帳務系統換版", "維運", "全部", 6, 10, 20, "現行版本沒有人敢改", "工程主管"],
        ["RM-12", "徵才頁改版", "機會", "單店", 6, 9, 13, "徵才團隊提出", "徵才產品人"],
        ["RM-13", "主管核准換班", "承諾", "連鎖", 3, 5, 8, "C-04 合約附約", "業務主管"],
        ["RM-14", "權限與稽核紀錄", "承諾", "連鎖", 5, 8, 12, "C-07 標單要求", "業務主管"],
        ["RM-15", "技術債：排班引擎測試", "維運", "全部", 4, 6, 10, "每次改規則都要人工回歸", "工程主管"],
        ["RM-16", "公開 API", "探索", "全部", 8, 14, 26, "兩家夥伴問過", "夥伴經理"]])
    write("commitments.csv", "commit_id,customer_id,form,promised,item_id,due,mrr_at_risk,penalty,who_promised".split(","), [
        ["C-01", A[0], "合約附約", "串接指定的薪資系統", "RM-01", "2027-03-31", lv[A[0]], "可終止合約", "業務主管"],
        ["C-02", A[1], "合約附約", "多店班表總覽", "RM-02", "2027-02-28", lv[A[1]], "減收兩個月月費", "業務主管"],
        ["C-03", A[2], "電子郵件", "工時上限提醒", "RM-03", "2027-02-28", lv[A[2]], "無", "業務主管"],
        ["C-04", A[3], "合約附約", "主管核准換班", "RM-13", "2027-03-31", lv[A[3]], "可終止合約", "業務主管"],
        ["C-05", A[4], "電子郵件", "工時上限提醒、薪資串接", "RM-03;RM-01", "2027-04-30", lv[A[4]], "無", "客戶成功"],
        ["C-06", "J01", "口頭", "日文介面", "RM-09", "2027-03-31", 0, "無", "執行長"],
        ["C-07", "新客戶", "標單", "稽核紀錄；薪資串接列為加分", "RM-14;RM-01", "2027-05-31", 0, "不成交", "業務主管"]])
    write("market_firms.csv", "industry,size_class,registrations,no_employee_share,shift_work_share,avg_sites".split(","), [
        ["餐飲", "1–4 人", 98_000, .46, .35, 1.0], ["餐飲", "5–29 人", 31_000, 0, .82, 1.1], ["餐飲", "30 人以上", 2_100, 0, .95, 7.5],
        ["零售", "1–4 人", 152_000, .55, .18, 1.0], ["零售", "5–29 人", 24_000, 0, .55, 1.2], ["零售", "30 人以上", 1_900, 0, .85, 9.0],
        ["診所", "1–4 人", 9_800, .10, .30, 1.0], ["診所", "5–29 人", 12_400, 0, .74, 1.05], ["診所", "30 人以上", 420, 0, .90, 2.6],
        ["其他", "1–4 人", 210_000, .60, .06, 1.0], ["其他", "5–29 人", 46_000, 0, .16, 1.1], ["其他", "30 人以上", 5_200, 0, .30, 2.0]])


def make_money(cust, ev):
    r = rng(11); mrr = np.zeros(N)
    idx = {m: i for i, m in enumerate(MONTHS)}; info = {c[0]: c for c in cust}
    delta = {}
    for cid, m, t, d, cause in ev: delta.setdefault(cid, np.zeros(N))[idx[m]] += d
    cash_in = np.zeros(N)
    pull = r.random(len(cust) + 1); prepay = 0.0
    for cid, d in delta.items():
        c = info[cid]; lv = np.cumsum(d); mrr += lv; s, e = idx[c[1]], (idx[c[2]] if c[2] else N)
        for j in range(s, e):
            if c[9] == "年繳": cash_in[j] += lv[j] * 12 if (j - s) % 12 == 0 else max(0, d[j]) * (12 - (j - s) % 12) if j > s else 0
            else: cash_in[j] += lv[j]
        if c[9] == "月繳" and not c[2] and s < N - 2 and pull[cid] < .30:       # 2026-11 年繳八五折：一次收 12 個月
            prepay += lv[N - 2] * 12 * .85; cash_in[N - 2] += lv[N - 2] * 12 * .85 - lv[N - 2]; cash_in[N - 1] -= lv[N - 1]
    spend = {}
    for row in csv.reader(open(OUT / "acquisition_spend.csv", encoding="utf-8")):
        if row[0] != "month": spend[row[0]] = spend.get(row[0], 0) + int(row[3])
    rows = []
    ai_cost = {}
    for row in list(csv.reader(open(OUT / "ai_usage.csv", encoding="utf-8")))[1:]:
        ai_cost[row[1]] = ai_cost.get(row[1], 0) + (int(row[3]) * 3 + int(row[4]) * 15) / 1e6 * 32   # 單價見 pslib/data.py
    flows = []
    for i, m in enumerate(MONTHS):
        jobs = 0 if i < 5 else min(74_000, 9_000 + 5_200 * (i - 5)) - max(0, i - 24) * 1_500 + int(r.normal(0, 2500))   # 徵才 2024-06 上線
        host = int(48_000 + .035 * mrr[i]); pay = int(.022 * (mrr[i] + jobs)); support = int(110_000 + 3_300 * i)
        rd = int(1_150_000 + 18_500 * i); ga = int(430_000 + 6_300 * i); ai = int(ai_cost.get(m, 0)); mk = spend[m]
        rows.append([m, int(mrr[i]), jobs, host + pay + ai, support, mk, rd, ga])
        flows.append(cash_in[i] + jobs - (host + pay + ai + support + mk + rd + ga))
    end = 17_200_000; bal = [0.0] * N; bal[-1] = end
    for i in range(N - 1, 0, -1): bal[i - 1] = bal[i] - flows[i] - (FUND if MONTHS[i] == FUND_M else 0)
    out = [[*x, int(cash_in[i] + x[2]), int(prepay) if i == N - 2 else 0, int(flows[i]), FUND if x[0] == FUND_M else 0, int(bal[i])] for i, x in enumerate(rows)]
    write("attendance_mrr.csv", ["month", "mrr"], [[m, int(ATT_MRR[i])] for i, m in enumerate(MONTHS)])
    d = []
    for i, m in enumerate(MONTHS):
        core = rows[i][3] - int(ai_cost.get(m, 0)) + int(rows[i][4] * .78)
        if i < 5: d.append([m, "排班", core]); continue
        jobs = 46_000 + int(r.normal(0, 1500))                              # 職缺版位採購與審核外包
        a = int(rows[i][4] * .12) if i >= ATT_FROM else 0
        d += [[m, "排班", core], [m, "出勤", a], [m, "徵才", jobs], [m, "AI 助理", int(ai_cost.get(m, 0)) + (int(rows[i][4] * .06) if i >= AI_FROM else 0)]]
    write("direct_costs.csv", ["month", "product", "amount"], d)
    write("finance_monthly.csv", "month,mrr,jobs_revenue,hosting_payment_ai,support,sales_marketing,rd,admin,cash_from_customers,of_which_prepay_campaign,net_cash_flow,funding,cash_end".split(","), out)


if __name__ == "__main__":
    c, e = make_customers(); make_usage(c); make_spend(); make_deals(c); make_psm(); make_cbc(); make_pmf(); make_ai(c); make_launch(); make_japan(); make_static(c, e); make_money(c, e)
    print("寫入", OUT, len(c), "家客戶", len(e), "筆 MRR 事件")
