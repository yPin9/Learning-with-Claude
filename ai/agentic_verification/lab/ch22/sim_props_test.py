"""Ch 22：讓 Hypothesis 取代整數 seed，直接產生「模擬世界裡的每一個選擇」。

- rng：st.randoms(use_true_random=False)。模擬器所有的亂數（延遲、同時間的先後、負載平衡、打字空檔）
  都向 Hypothesis 要，所以縮小時會一起往「延遲最短、空檔為 0、選第一台」縮。
- plan：alice、bob 各記幾筆、金額與權重。
- drops：要丟掉第幾則訊息（取代機率丟包，縮小時會刪到只剩必要的那幾則）。
檔名用 *_test.py：Ch 15 實測過，Hypothesis 不會從「像測試檔」的檔案收集字面常數。
"""

from __future__ import annotations

from typing import Any

from hypothesis import given, note, settings
from hypothesis import strategies as st

from ledger import QUIET, run

expense = st.fixed_dictionaries(
    {"amount": st.integers(1, 10_000), "weights": st.sampled_from([[1, 1, 1], [1, 1, 0], [2, 1, 1], [0, 1, 1]])}
)


def to_plan(a: list[dict[str, Any]], b: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    return {
        "alice": [{"id": f"a{k}", "payer": "alice", **e} for k, e in enumerate(a, 1)],
        "bob": [{"id": f"b{k}", "payer": "bob", **e} for k, e in enumerate(b, 1)],
    }


plans = st.builds(to_plan, st.lists(expense, max_size=3), st.lists(expense, max_size=3))
drops = st.sets(st.integers(1, 40), max_size=3)   # 要丟掉第幾則訊息


def check_safety(version: str, rng: Any, plan: dict[str, Any], drop: set[int]) -> None:
    r = run(rng, version, QUIET, plan=plan, drop_set=drop)
    note("\n".join(r.sim.trace))
    note(f"violations={r.violations} {' '.join(r.detail)}")
    assert "LOST" not in r.violations, "lost update"
    assert "DUP" not in r.violations, "applied twice"


@settings(database=None, deadline=None, max_examples=300)
@given(rng=st.randoms(use_true_random=False), plan=plans, drop=drops)
def test_v1(rng: Any, plan: dict[str, Any], drop: set[int]) -> None:
    check_safety("v1", rng, plan, drop)


@settings(database=None, deadline=None, max_examples=300)
@given(rng=st.randoms(use_true_random=False), plan=plans, drop=drops)
def test_v2(rng: Any, plan: dict[str, Any], drop: set[int]) -> None:
    check_safety("v2", rng, plan, drop)


@settings(database=None, deadline=None, max_examples=300)
@given(rng=st.randoms(use_true_random=False), plan=plans, drop=drops)
def test_v3(rng: Any, plan: dict[str, Any], drop: set[int]) -> None:
    check_safety("v3", rng, plan, drop)
