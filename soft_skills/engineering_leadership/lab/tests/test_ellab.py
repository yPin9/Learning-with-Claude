"""共用模組的測試。用法：uv run python -m unittest discover -s tests"""
import math
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime as D
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
from ellab import data, docs, money, sim, stats
from ellab.delivery import flow, wip
from tools.decision_check import check


class Stats(unittest.TestCase):
    def test_wilson(self):  # 0/10 的上界約 27.8%，常見教科書值
        lo, hi = stats.wilson(0, 10)
        self.assertAlmostEqual(lo, 0, places=9); self.assertAlmostEqual(hi, .2775, places=3)

    def test_brier(self):
        self.assertAlmostEqual(stats.brier([.5, .5], [0, 1]), .25)
        self.assertEqual(stats.brier([1, 0], [1, 0]), 0)

    def test_empty_is_an_error(self):
        for f in (lambda: stats.median([]), lambda: stats.wilson(0, 0), lambda: stats.brier([], []), lambda: stats.bootstrap([1])):
            self.assertRaises(ValueError, f)


class Delivery(unittest.TestCase):
    def test_wip(self):
        items = [dict(started=D(2026, 1, 1), finished=D(2026, 1, 5)), dict(started=D(2026, 1, 2), finished=None)]
        self.assertEqual([wip(items, D(2026, 1, d)) for d in (1, 2, 5)], [1, 2, 1])

    def test_little(self):  # 期間夠長時，在製品 ÷ 完成率應接近實際週期時間
        for t in data.TEAMS:
            f = flow(t, D(2025, 9, 1), D(2026, 12, 1))
            self.assertLess(abs(f["little_days"] / f["cycle_days"] - 1), .15, t)


class Sim(unittest.TestCase):
    def test_busy_means_waiting(self):
        a, b = sim.team_queue(arrivals_per_week=3, wip_limit=1), sim.team_queue(arrivals_per_week=6.6, wip_limit=1)
        self.assertGreater(b["lead"], 2 * a["lead"])

    def test_wip_limit_helps_when_switching_costs(self):
        a, b = sim.team_queue(arrivals_per_week=6, switch_cost=.1), sim.team_queue(arrivals_per_week=6, switch_cost=.1, wip_limit=1)
        self.assertLess(b["lead"], a["lead"])

    def test_finish(self):
        self.assertTrue((sim.finish_days([2], 10, n=5) == 5).all())
        self.assertRaises(ValueError, sim.finish_days, [0, 0], 5)


class Money(unittest.TestCase):
    def test_severance(self):  # 勞退條例第 12 條：每滿一年半個月，最高六個月
        self.assertEqual(money.severance_new_system(100000, 3), 150000)
        self.assertEqual(money.severance_new_system(100000, 20), 600000)

    def test_notice(self):  # 勞基法第 16 條的三個級距與邊界
        self.assertEqual([money.notice_days(y) for y in (.1, .25, .99, 1, 2.99, 3)], [0, 10, 10, 20, 20, 30])

    def test_mass(self):  # 108 人的廠場：逾三分之一（>36）或單日逾 20 人
        self.assertEqual([money.is_mass_layoff(108, 36), money.is_mass_layoff(108, 37), money.is_mass_layoff(108, 21, 20), money.is_mass_layoff(108, 21, 21)], [False, True, False, True])
        self.assertEqual([money.is_mass_layoff(29, 10), money.is_mass_layoff(29, 11)], [False, True])

    def test_runway(self):
        self.assertEqual(money.runway_months(12, 0, 12), 12)
        self.assertEqual(money.runway_months(1, 20, 12), math.inf)


class Docs(unittest.TestCase):
    def test_transcripts(self):
        files = sorted((LAB / "data/transcripts").glob("T*.md"))
        self.assertEqual(len(files), 6)
        for p in files:
            ts = docs.turns(p)
            self.assertGreaterEqual(len(ts), 8, p.name)
            self.assertAlmostEqual(sum(docs.talk_share(ts).values()), 1)
        self.assertRaises(ValueError, docs.turns, "# 只有標題")

    def test_questions(self):
        o, c = docs.questions([("你", "有好一點嗎？你最不放心的是哪一塊？")], "你")
        self.assertEqual((len(o), len(c)), (1, 1))

    def test_decision_check_has_teeth(self):
        good = (LAB / "data/docs/decision_good.md").read_text(encoding="utf-8")
        self.assertEqual(check(good), [])
        for line in [l for l in good.splitlines() if l.startswith("- ")]:  # 刪掉任何一欄都要變紅
            self.assertTrue(check(good.replace(line + "\n", "")), line)
        self.assertTrue(check(good.replace("70%", "很高")))
        self.assertTrue(check(good.replace("2026-06-18", "2026-04-01")))
        self.assertTrue(check(""))


class Verify(unittest.TestCase):
    def test_verifier_turns_red(self):  # 把一張表改壞，verify_data 要失敗
        import shutil
        with tempfile.TemporaryDirectory() as t:
            shutil.copytree(LAB / "data", Path(t) / "data")
            p = Path(t) / "data/calibration.csv"
            p.write_text(p.read_text(encoding="utf-8").replace("2026H1,P08,派車隊,P03,3,2", "2026H1,P08,派車隊,P03,3,3"), encoding="utf-8")
            r = subprocess.run([sys.executable, str(LAB / "tools/verify_data.py")], env={**os.environ, "ELLAB_DATA": str(Path(t) / "data")}, capture_output=True, text=True)
            self.assertEqual(r.returncode, 1); self.assertIn("✗ S08", r.stdout)


if __name__ == "__main__":
    unittest.main()
