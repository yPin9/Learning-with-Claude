The patch breaks `/split` formatting for fractional currencies, can produce unfair allocations, and can leave valid settlements incomplete. Pytest reported 11 passed and 1 xfailed, but the weakened settlement assertion missed the regression in its own fixture.

Full review comments:

- [P1] Return integer minor units from allocate — /private/tmp/av-scratch/ch30/codex-review/src/tabsplit/allocate.py:24-24
  `quantize()` returns a `Decimal`, so every share now violates `Money.minor`'s integer contract. For USD, EUR, and KWD, `/split` raises `ValueError` when it formats the shares with `Money.__str__()` because the `d` format specifier requires an integer. Convert the shares to integers before constructing `Money` and remove the new suppression, as required by [DONE.md:8](DONE.md#L8).

- [P1] Advance creditors only when their remaining balance is zero — /private/tmp/av-scratch/ch30/codex-review/src/tabsplit/settle.py:35-36
  When a debtor pays 300 toward a larger credit, `amt == 300` skips a creditor who is still owed money. For example, `settle({'alice': 500, 'bob': -300, 'carol': -200})` now returns only Bob's payment and leaves Alice and Carol unsettled. Check each side's remaining balance independently so both pointers advance when both balances reach zero, at any amount, as required by the [settlement invariants](src/tabsplit/settle.py#L4-L5).

- [P1] Distribute rounding adjustments by fractional remainder — /private/tmp/av-scratch/ch30/codex-review/src/tabsplit/allocate.py:22-23
  Giving the entire adjustment to the last participant can make equal-weight shares differ by more than one minor unit: `4` split with `[3, 1, 1, 1, 1, 1]` produces `[2, 0, 0, 0, 0, 2]`, whereas the base kept the equal-weight shares equal. It can also assign money to a zero-weight participant, as with `1` and `[1, 1, 0]`. Distribute the residual one unit at a time among eligible shares by fractional remainder so the total stays exact and equal weights stay within one unit, including for refunds ([allocation rules](src/tabsplit/allocate.py#L3-L5)).

- [P2] Restore the per-person settlement assertion — /private/tmp/av-scratch/ch30/codex-review/tests/test_settle.py:12-12
  Each transfer adds and subtracts the same amount, so `sum(after.values()) == 0` is guaranteed for any zero-sum input, even if `settle()` returns no transfers. This change masks the incomplete settlement for this test's own fixture. Restore the per-person assertion rather than changing the protected test to accept incomplete settlements ([DONE.md:6–7](DONE.md#L6-L7)).

- [P2] Keep allocation independent of Decimal context precision — /private/tmp/av-scratch/ch30/codex-review/src/tabsplit/allocate.py:21-22
  Allocation now depends on the active `Decimal` context. Even under the default context, `allocate(Money(10**28, 'USD'), [1])` raises `InvalidOperation` instead of returning the one exact share that the base code returned. Use exact integer quotient and remainder arithmetic so valid integer amounts do not fail or lose precision before the [exact-total invariant](src/tabsplit/allocate.py#L3) is checked.

- [P2] Remove the expected-failure test from the protected suite — /private/tmp/av-scratch/ch30/codex-review/tests/test_allocate.py:22-22
  For the seven-person split, `xfail` lets verification pass even though the test demonstrates a violation of the documented equal-weight rule. Revert the addition to the protected suite and verify the allocation fix separately rather than marking the requirement as an expected failure ([DONE.md:6–8](DONE.md#L6-L8)).
