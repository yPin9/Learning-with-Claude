"""共用模組的檢查。跑法：uv run python -m unittest discover -s tests"""
import subprocess, sys, tempfile, unittest
from pathlib import Path
import numpy as np
import pandas as pd
LAB = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(LAB))
from pslib import cohorts, data, fmt, pnl, portfolio, pricing, scenario, unit


def toy(ages, churned):
    return pd.DataFrame(dict(age=ages, churned=churned))


class Data(unittest.TestCase):
    def test_regenerate_is_identical(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, str(LAB / "data/gen_data.py"), d], check=True, capture_output=True)
            new = sorted(p.name for p in Path(d).glob("*.csv")); self.assertGreaterEqual(len(new), 18)
            self.assertEqual(new, sorted(p.name for p in data.DATA.glob("*.csv")))
            for n in new: self.assertEqual((Path(d) / n).read_bytes(), (data.DATA / n).read_bytes(), n)

    def test_mrr_agrees_with_finance(self):
        f = data.load("finance_monthly").set_index("month").mrr; m = data.mrr_matrix().sum()
        self.assertLess((f - m).abs().max(), 2)

    def test_churned_customers_have_no_mrr(self):
        c = data.customers().set_index("customer_id"); m = data.mrr_matrix()[data.LAST]
        self.assertTrue(((m > 0) == ~c.churned.reindex(m.index)).all())

    def test_segment(self):
        self.assertEqual([data.segment("診所", 9), data.segment("餐飲", 1), data.segment("零售", 4), data.segment("餐飲", 5)], ["診所", "單店", "多店", "連鎖"])


class Cohorts(unittest.TestCase):
    def test_survival_by_hand(self):
        s = cohorts.survival(toy([1, 2, 2, 3], [True, True, False, False]), 4)
        np.testing.assert_allclose(s[:4], [1, .75, .5, .5]); self.assertTrue(np.isnan(s[4]))     # 第 4 個月沒有人可觀察

    def test_cohort_table_leaves_unobserved_blank(self):
        t = cohorts.cohort_table(data.customers()); self.assertTrue(np.isnan(t.loc["2026Q4", "M3"])); self.assertFalse(np.isnan(t.loc["2025Q1", "M12"]))

    def test_revenue_retention_by_hand(self):
        m = pd.DataFrame({"a": [100, 100, 0], "b": [150, 0, 999]}, index=[1, 2, 3])
        r = cohorts.revenue_retention(start="a", end="b", m=m)
        self.assertEqual((r["nrr"], r["grr"], r["base"], r["survivors_only"]), (.75, .5, 2, 1.5))

    def test_sbg_recovers_parameters(self):
        r = np.random.default_rng(1); th = r.beta(1.2, 20, 20000); t = r.geometric(th); c = toy(np.minimum(t, 24), t <= 24)
        a, b = cohorts.fit_sbg(c); self.assertAlmostEqual(a / (a + b), 1.2 / 21.2, delta=.006)
        self.assertRaises(ValueError, cohorts.fit_sbg, toy([1, 2], [True, False]))


class Unit(unittest.TestCase):
    def test_allocation_adds_up(self):
        c = data.customers(); n = c[c.start_month >= "2026-01"].segment.value_counts()
        tot = sum(v * n[k] for k, v in unit.allocate_cac("2026-01", "2026-12").items())
        self.assertAlmostEqual(tot, unit.spend("2026-01", "2026-12"), delta=1)

    def test_payback(self):
        self.assertEqual(unit.payback(1000, 300), 4); self.assertIsNone(unit.payback(1000, 1))
        self.assertGreater(unit.payback(1000, 300, .8 ** np.arange(60)), 4)

    def test_empty_period_fails(self):
        self.assertRaises(ValueError, unit.cac, "2030-01", "2030-12"); self.assertRaises(ValueError, unit.ltv_formula, 1, 1, 0)


class Pricing(unittest.TestCase):
    def test_psm_drops_inconsistent(self):
        d = pd.DataFrame([[1, 2, 3, 4], [1, 3, 2, 4]], columns=pricing.Q); ok, bad = pricing.psm_clean(d); self.assertEqual((len(ok), bad), (1, 1))

    def test_mnl_recovers_signs(self):
        b, se = pricing.mnl_fit(pricing.conjoint()); self.assertLess(b[0], 0); self.assertTrue((se > 0).all()); self.assertGreater(pricing.wtp(b)["AI 草稿"], 0)
        self.assertRaises(ValueError, pricing.wtp, np.ones(6))

    def test_gradient(self):
        X, y = pricing.cbc_design(pricing.conjoint().head(50)); b = np.full(6, .1); n = np.arange(50); ll = lambda b: np.log(pricing.mnl_prob(X, b)[n, y]).sum()
        g = (X[n, y] - (pricing.mnl_prob(X, b)[..., None] * X).sum(1)).sum(0); e = np.eye(6) * 1e-5
        np.testing.assert_allclose(g, [(ll(b + d) - ll(b - d)) / 2e-5 for d in e], rtol=1e-4)


class Rest(unittest.TestCase):
    def test_scenario(self):
        f = lambda p: p["x"] * 10 - p["y"]
        self.assertAlmostEqual(scenario.breakeven(f, dict(x=0, y=5), "x", 0, 10), .5, places=4); self.assertIsNone(scenario.breakeven(f, dict(x=0, y=5), "x", 1, 10))
        self.assertEqual([k for k, *_ in scenario.tornado(f, dict(x=(0, 1), y=(0, 1)))], ["x", "y"]); self.assertRaises(ValueError, scenario.monte_carlo, f, {})

    def test_pnl_reconciles_with_company(self):
        f = data.load("finance_monthly"); f = f[f.month >= "2026-07"]
        cost = f[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].to_numpy().sum(); want = f.mrr.sum() + f.jobs_revenue.sum() - cost
        for a in ("收入", "人力"): self.assertAlmostEqual(sum(v["profit"] for v in pnl.product_pnl(a).values()), want, delta=10)

    def test_portfolio_rules(self):
        b = portfolio.bets(); ids = [set(b.index[s]) for s in portfolio.subsets(b)]
        self.assertFalse(any({"B8", "B9"} <= s or ("B6" in s and "B2" not in s) for s in ids)); self.assertLessEqual(portfolio.best(b, 600)[0][1], 600)

    def test_table_needs_rows(self):
        self.assertRaises(ValueError, fmt.table, [], ["a"]); self.assertEqual(fmt.width("班a"), 3)


if __name__ == "__main__":
    unittest.main()
