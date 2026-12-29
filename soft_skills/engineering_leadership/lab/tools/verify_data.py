"""檢查合成資料：能不能重現、埋好的訊號還在不在。用法：uv run python tools/verify_data.py [--brief]

不加 --brief 會印出每個埋好的訊號，等於先看答案；練習還沒做完請加。
一項不符就 exit 1。改了 gen_data.py 之後一定要跑；教材裡的數字都靠這些訊號。
"""
import filecmp
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import AI_DAY, DATA, LAB, REVIEW_DAY, T1, T2, T3, between, finance, people, rows
from ellab.delivery import dora, flow, reviewer_share, stages
from ellab.money import annual_cost, runway_months
from ellab.stats import brier, median

results = []
BRIEF = "--brief" in sys.argv[1:]


def ok(sid, what, passed, seen):
    results.append(bool(passed))
    if not BRIEF:
        print(f"{'✓' if passed else '✗'} {sid} {what}｜{seen}")
    elif not passed:
        print(f"✗ {sid} 不符")


def reproducible():
    with tempfile.TemporaryDirectory() as t:
        subprocess.run([sys.executable, str(LAB / "data/gen_data.py"), t], check=True, capture_output=True)
        made = sorted(p.name for p in Path(t).iterdir())
        diff = [n for n in made if not filecmp.cmp(Path(t) / n, DATA / n, shallow=False)]
    ok("S00", "重跑產生器得到相同的檔案", len(made) == 17 and not diff, f"{len(made)} 個檔案，不同 {diff or '沒有'}")


def main():
    reproducible()
    n = [len(people(on=d)) for d in (T1, T2, T3)]
    ok("S01", "三個時點的工程人數", n == [34, 36, 38], n)
    prs = [p for p in rows("prs") if p["team"] == "派車隊"]
    a, b = stages(between(prs, "deployed", D(2025, 7, 1), T1)), stages(between(prs, "deployed", AI_DAY, D(2026, 10, 1)))
    ok("S02", "派車隊變慢在等審查，不在寫", b["等審查"] > 3 * a["等審查"] and b["寫"] < a["寫"], f"等審查 {a['等審查']:.0f}→{b['等審查']:.0f} 小時，寫 {a['寫']:.0f}→{b['寫']:.0f}")
    sh = dict(reviewer_share(between(prs, "opened", REVIEW_DAY, AI_DAY)))
    ok("S03", "審查集中在承恩（P04）", .4 < sh["P04"] < .6, f"{sh['P04']:.0%}")
    late = dict(reviewer_share(between(prs, "opened", D(2026, 5, 8), D(2026, 6, 18))))
    ok("S04", "5/8 改規則之後，承恩的占比沒有下降", late["P04"] > .45, f"{late['P04']:.0%}")
    x, y = dora("司機隊", D(2026, 1, 1), T2), dora("司機隊", T2, D(2027, 1, 1))
    f1, f2 = flow("司機隊", D(2026, 1, 1), T2), flow("司機隊", T2, D(2027, 1, 1))
    ok("S05", "司機隊部署次數暴增，完成量沒有", y["deploys_per_week"] > 8 * x["deploys_per_week"] and f2["done_per_week"] < 1.1 * f1["done_per_week"] and y["empty_deploys"] > 100,
       f"每週部署 {x['deploys_per_week']:.1f}→{y['deploys_per_week']:.1f}，完成 {f1['done_per_week']:.1f}→{f2['done_per_week']:.1f}，空部署 {y['empty_deploys']}")
    w = [i for i in rows("work_items") if i["team"] == "帳務隊"]
    blk = [i for i in w if i["blocked_days"] > 0]
    ok("S06", "帳務隊常在等平台隊", len(blk) / len(w) > .28 and sum(i["waiting_on"] == "平台隊" for i in blk) / len(blk) > .7, f"{len(blk) / len(w):.0%} 被卡住，其中 {sum(i['waiting_on'] == '平台隊' for i in blk) / len(blk):.0%} 等平台隊")
    sc = defaultdict(list)
    for r in rows("reviews"):
        sc[(r["period"], r["person_id"], r["rater_role"])].append(r["score"])
    avg = lambda per, pid, role: sum(sc[(per, pid, role)]) / len(sc[(per, pid, role)])
    cal = rows("calibration")
    gap = lambda m: (lambda v: sum(v) / len(v))([avg(c["period"], c["person_id"], "manager") - avg(c["period"], c["person_id"], "peer") for c in cal if c["manager_id"] == m])
    ok("S07", "詩涵（P18）給分鬆、家豪（P24）給分嚴", gap("P18") > .3 and gap("P24") < -.4, f"主管減同事：{gap('P18'):+.2f}、{gap('P24'):+.2f}")
    who = {p["person_id"]: p for p in rows("people")}
    down = [c for c in cal if c["final"] < c["proposed"]]
    ok("S08", "校準時往下調的人都是遠端或請過長假", len(down) == 5 and all(who[c["person_id"]]["work_mode"] == "remote" or who[c["person_id"]]["leave_days_2026h1"] > 30 for c in down), f"{len(down)} 人：{'、'.join(c['person_id'] for c in down)}")
    ok("S09", "俊傑（P07）調隊前後的主管評分", avg("2025H2", "P07", "manager") - avg("2026H1", "P07", "manager") >= 1, f"{avg('2025H2', 'P07', 'manager'):.2f}→{avg('2026H1', 'P07', 'manager'):.2f}")
    hw = [c for c in rows("candidates") if c["homework"]]
    quit_ = [c for c in hw if c["outcome"] == "作業題沒有交"]
    ok("S10", "作業題流失的都是在職的人", len(quit_) / len(hw) > .4 and all(c["employed"] for c in quit_), f"{len(quit_)}/{len(hw)} 沒有交，在職 {sum(c['employed'] for c in quit_)}")
    inc = rows("incidents")
    dur = {k: median(i["mitigated_min"] - i["detected_min"] for i in inc if i["commander_is_fixer"] == k) for k in (0, 1)}
    ok("S11", "指揮兼修復的事故比較久（小樣本）", dur[1] > 1.5 * dur[0], f"{dur[0]:.0f} 對 {dur[1]:.0f} 分鐘")
    fc = rows("forecasts")
    bs = brier([f["probability"] for f in fc], [f["happened"] for f in fc])
    ok("S12", "你的預測過度自信", bs > .25, f"Brier {bs:.3f}，平均說 {sum(f['probability'] for f in fc) / len(fc):.0%}，實際 {sum(f['happened'] for f in fc) / len(fc):.0%}")
    cm = rows("commitments")
    hit = {d: (sum(c["actual_days"] <= c["promised_days"] for c in cm if c["dept"] == d), sum(c["dept"] == d for c in cm)) for d in ("業務", "產品", "工程")}
    p90 = sum(c["actual_days"] <= c["eng_p90_days"] for c in cm)
    ok("S13", "業務的承諾多半遲到；九成估計只有約六成準", hit["業務"][0] <= 2 and p90 / len(cm) < .7, f"{hit}，九成估計 {p90}/{len(cm)}")
    f = finance()
    cost = annual_cost(T3)
    m = runway_months(f["cash"], f["arr"], sum(cost))
    ok("S14", "現金可用月數低於董事會要求", 13 < m < 16 < f["board_ask"]["min_runway_months"], f"{m:.1f} 個月，要求 {f['board_ask']['min_runway_months']}")
    ok("S15", "財務檔的工程人數和人事表一致", f["headcount"]["engineering"] == n[2] and f["arr"] == f["customers"] * f["avg_annual_contract"], f["headcount"]["engineering"])
    sv = [r for r in rows("survey") if r["quarter"] == "2026Q4"]
    cnt = {t: sum(r["team"] == t for r in sv) for t in {r["team"] for r in sv}}
    ok("S16", "帳務隊最後一季填答太少，不能公布分隊結果", cnt["帳務隊"] < 5, f"{cnt['帳務隊']} 份")
    bad = len(results) - sum(results)
    print(f"資料檢查：{len(results)} 項，{bad} 項不符")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
