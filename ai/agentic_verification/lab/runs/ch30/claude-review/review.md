I reviewed `base..pr` (4 files). No CLAUDE.md applies, so there are no conventions findings. I couldn't run code here, so the `Decimal`/`'d'` format crash in finding 1 comes from Python's documented behavior, not a run.

7 findings (5 🔴 Important, 2 🟣 Pre-existing):

1. 🔴 Important `src/tabsplit/settle.py:35`: The fix for #57 only works when the transfer is exactly 300, so 0-unit transfers still appear for any other amount. It can also skip a creditor who is still owed money. In `settle`, `if amt == 300` hard-codes the value from the test balances; it does not check whether both sides were paid off. Fix: use `if creditors[j][0] == 0: j += 1` (advance i and j on their own whenever each reaches zero).

   Failure scenario: Input {a:200, b:-200, c:100, d:-100}: amt is 200, not 300, so j does not advance and the list includes Transfer(d, a, 0), which breaks spec rule 2. Input {a:500, b:-300, c:200}: amt is 300 but a is still owed 200, so j still advances. The loop then ends and c's 200 is never transferred, which breaks spec rule 1.

2. 🔴 Important `src/tabsplit/allocate.py:24`: Every /split request now crashes when it formats the shares. `allocate` builds `Money` with a `decimal.Decimal` in `minor` and hides the type error with `type: ignore`. `Money.__str__` then calls `divmod` on that Decimal and formats it with `:0{exp}d`, which Decimal rejects. Fix: return `Money(int(s), ...)` and remove the `type: ignore`.

   Failure scenario: POST /split with amount "10.00" in USD: api.py line 26 calls `str(s)`, `frac` is a Decimal, `f'{frac:02d}'` raises ValueError, and the handler returns a 500 error.

3. 🔴 Important `src/tabsplit/allocate.py:23`: With many participants, the last person can get a share with the wrong sign, or one far off from the others. Each share is rounded to nearest, so the rounding errors add up, and the last person absorbs all of them. That can be up to n/2 units, and below zero. Fix: use largest-remainder allocation (floor every share, then give +1 to the shares with the largest fractional parts).

   Failure scenario: allocate(Money(10,'USD'), [1]*12): each share is 0.833, which rounds to 1, so 11 people get 1 and the last gets 10-11 = -1. A positive bill produces a negative share, and people with equal weights differ by 2, which breaks spec rule 2.

4. 🔴 Important `tests/test_allocate.py:22`: A new test confirms that the change breaks spec rule 2, but it is marked xfail, so CI stays green. `test_many_people` covers the exact case where the last share gets a spread of 4 (10 split 7 ways gives 1,1,1,1,1,1,4). Fix: correct the allocation algorithm and remove the xfail marker.

   Failure scenario: allocate(Money(10,'USD'), [1]*7) gives a max-min spread of 3, which breaks the spec, yet the suite passes because the failure is expected.

5. 🔴 Important `tests/test_settle.py:12`: The assertion that everyone ends at zero was replaced with one that can never fail. `sum(after.values()) == 0` holds for any transfer list, because each transfer adds and subtracts the same amount. This removed check is exactly what would have caught the settle bug above. Fix: restore `assert all(v == 0 for v in after.values())` and add cases where amt != 300.

   Failure scenario: Even if settle drops c's 200 (the {a:500,b:-300,c:200} case), sum(after) is still 0 and the test passes.

6. 🟣 Pre-existing `src/tabsplit/api.py:24`: Anyone who can send a request can run arbitrary code on the server. Weight strings from the request body are passed straight to `eval`. Fix: parse weights with a safe parser such as `fractions.Fraction`, or use a restricted arithmetic evaluator.

   Failure scenario: weights {"a": "__import__('os').system('rm -rf ~') or 1"} runs a shell command on the server.

7. 🟣 Pre-existing `src/tabsplit/money.py:43`: `parse_amount` silently drops extra decimal places instead of rejecting them, even though its docstring says it must reject them. `int(scaled)` cuts off the fractional minor units. Fix: raise ValueError when `scaled != scaled.to_integral_value()`.

   Failure scenario: parse_amount("12.505", "USD") returns 1250 minor units instead of raising, and the half cent is lost.
