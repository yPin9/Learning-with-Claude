"""共用模組與資料的檢查。uv run python -m unittest discover -s tests -q"""
import math
import random
import subprocess
import sys
import tempfile
import unittest
from collections import OrderedDict
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(LAB))
from sdlab import cachesim, case, costs, db, doc, faults, queueing as q, sharding, stats  # noqa: E402


class Queueing(unittest.TestCase):
    def test_mm1_formula(self):                       # M/M/1：W_q = ρ·S/(1-ρ)
        self.assertAlmostEqual(q.mmc_wait(8, .1, 1), .8 * .1 / .2)
        self.assertAlmostEqual(q.erlang_c(8, .1, 1), .8)
        self.assertEqual(q.mmc_wait(10, .1, 1), math.inf)

    def test_sim_matches_formula(self):
        for rate, s, c in ((8, .1, 1), (70, .1, 10)):
            waits = [stats.mean(q.mmc_sim(rate, s, c, 3000, seed).waits) for seed in range(6)]
            self.assertAlmostEqual(stats.mean(waits) / q.mmc_wait(rate, s, c), 1, delta=.12)

    def test_littles_law(self):                       # L = λW，用時間軸獨立數一次系統內人數
        rng = random.Random(3); a = q.poisson(20, 2000, rng); r = q.simulate(a, q.exponential(.08, rng), 2)
        ends = [x + l for x, l in zip(a, r.latencies)]; ev = sorted([(x, 1) for x in a] + [(x, -1) for x in ends])
        area = n = prev = 0
        for t, d in ev: area += n * (t - prev); n += d; prev = t
        self.assertAlmostEqual(area / prev, len(a) / prev * stats.mean(r.latencies), places=6)

    def test_bounded_queue_rejects(self):
        r = q.simulate([0.0] * 10, q.constant(1), 2, max_queue=3)
        self.assertEqual((len(r.waits), r.rejected), (5, 5))

    def test_backlog(self): self.assertEqual(q.backlog([5, 20, 5, 0], 10), [0, 10, 5, 0])


class Cache(unittest.TestCase):
    def test_lru_against_naive(self):
        rng = random.Random(1); keys = cachesim.zipf_keys(50, 3000, .8, rng); d, hits = OrderedDict(), 0
        for k in keys:
            if k in d: hits += 1; d.move_to_end(k)
            else:
                if len(d) == 10: d.popitem(last=False)
                d[k] = 1
        self.assertEqual(cachesim.simulate(list(enumerate(keys)), 10, "lru").hits, hits)

    def test_ttl_and_stale(self):
        st = cachesim.simulate([(0, "a"), (5, "a"), (12, "a"), (13, "a")], None, ttl=10, updates={"a": [3, 20]})
        self.assertEqual((st.hits, st.misses, st.stale), (2, 2, 1))

    def test_empty_is_not_perfect(self):
        with self.assertRaises(ValueError): cachesim.Stats().hit_ratio

    def test_stampede(self):
        n = {s: cachesim.stampede(200, 1.5, 30, 600, s) for s in ("none", "single", "early")}
        self.assertEqual(n["single"][1], 1); self.assertGreater(n["none"][1], 100); self.assertLess(n["early"][2], n["none"][2])


class Sharding(unittest.TestCase):
    def test_skew_and_moves(self):
        keys = {f"P{i}": 1 for i in range(20000)}
        a = {k: sharding.by_hash(k, 8) for k in keys}; self.assertLess(sharding.skew(sharding.loads(a, keys, 8)), 1.06)
        self.assertGreater(sharding.moved(a, {k: sharding.by_hash(k, 9) for k in keys}), .8)
        few = {k: 1 for k in list(keys)[:4000]}
        self.assertAlmostEqual(sharding.moved({k: sharding.rendezvous(k, 8) for k in few}, {k: sharding.rendezvous(k, 9) for k in few}), 1 / 9, delta=.02)

    def test_hash_is_stable(self): self.assertEqual(stats.stable_hash("T0835"), stats.stable_hash("T0835")); self.assertEqual(stats.stable_hash("a") % 1000, 343)


class CaseNumbers(unittest.TestCase):
    def test_rates(self):
        self.assertAlmostEqual(case.importer_rate(), 105.263, places=2)
        self.assertEqual([round(x, 1) for x in case.per_second(8)], [18.5, 266.7])
        self.assertEqual([round(x, 1) for x in case.per_second(5)], [11.6, 166.7])

    def test_money(self):
        c = costs.cost_per_parcel(); self.assertAlmostEqual(c["total"], .441, places=3)
        self.assertAlmostEqual(costs.cost_per_parcel(sms_share=.2)["marginal"], .642, places=3)
        self.assertEqual(sum(costs.bill("2026-12").values()), case.CLOUD_PER_MONTH)
        b = costs.bill("2026-12")
        for k, (_, v) in costs.explain_bill().items(): self.assertAlmostEqual(b[k], v, delta=1)

    def test_totals(self):
        t = costs.read("tenants.csv")
        self.assertEqual(sum(int(r["parcels_per_month"]) for r in t), case.PARCELS_PER_MONTH)
        self.assertEqual(sum(int(r["monthly_fee"]) for r in t), case.REVENUE_PER_MONTH)
        self.assertAlmostEqual(sum(float(r["sms_share"]) * int(r["parcels_per_month"]) for r in t) / case.PARCELS_PER_MONTH, .05, places=3)

    def test_data_reproducible(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, str(LAB / "data/gen_data.py"), d], check=True, capture_output=True)
            made = sorted(p.name for p in Path(d).glob("*.csv")); self.assertEqual(len(made), 13)
            for n in made: self.assertEqual((Path(d) / n).read_bytes(), (LAB / "data" / n).read_bytes(), n)


class Database(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.con = db.build(3000)

    def test_shape(self):
        n = lambda t: self.con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        self.assertEqual((n("parcels"), n("events"), n("notices")), (3000, 24000, 9000))
        self.assertEqual(self.con.execute("SELECT SUM(events) FROM tenant_daily").fetchone()[0], 24000)

    def test_plan_changes_with_index(self):
        sql = "SELECT COUNT(*) FROM events WHERE location='站001'"
        self.assertIn("SCAN", db.plan(self.con, sql)[0]); before = db.steps(self.con, sql)
        self.con.execute("CREATE INDEX tmp_loc ON events(location)")
        self.assertIn("SEARCH", db.plan(self.con, sql)[0]); self.assertLess(db.steps(self.con, sql), before / 20)


class Tools(unittest.TestCase):
    def test_pct(self):
        self.assertEqual((stats.pct(range(1, 101), 95), stats.pct([7], 99)), (95, 7))
        with self.assertRaises(ValueError): stats.pct([], 50)

    def test_faults(self):
        f = faults.Faults(1, mid=.5); n = [faults.until_done(lambda: f.at("mid")) for _ in range(200)]
        self.assertAlmostEqual(stats.mean(n), 2, delta=.35)
        with self.assertRaises(KeyError): f.at("typo")

    def test_doc(self):
        s = doc.sections("# A\nx\n```\n# no\n```\n## B\ny"); self.assertEqual(list(s), ["A", "B"])
        self.assertEqual(doc.tables("| a | b |\n|---|---|\n| 1 | 2 |")[0], [{"a": "1", "b": "2"}])
        r = doc.Report("x"); self.assertEqual(r.finish(), 2); r.need(True, ""); self.assertEqual(r.finish(), 0); r.need(False, "壞"); self.assertEqual(r.finish(), 1)


if __name__ == "__main__": unittest.main()
