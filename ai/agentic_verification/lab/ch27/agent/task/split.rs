// 等權重分帳：total（最小貨幣單位，可為負）分給 n 個人。
use vstd::prelude::*;
mod common;
use common::*;

verus! {

fn split(total: i64, n: i64) -> (r: Vec<i64>)
    requires 1 <= n <= 1000, -1_000_000_000 <= total <= 1_000_000_000,
    ensures
        r.len() == n,
        sum(r@) == total,
        fair(r@),
{
    let (q, rem) = floor_divmod(total, n);
    let mut r: Vec<i64> = Vec::new();
    proof { lemma_sum_push(r@, (q + rem) as i64); }
    r.push(q + rem);
    let mut i: i64 = 1;
    while i < n
        invariant
            1 <= i <= n <= 1000,
            -1_000_000_000 <= q <= 1_000_000_000,
            0 <= rem < n,
            q * n + rem == total,
            r.len() == i,
            sum(r@) == q * i + rem,
            r@[0] == q + rem,
            forall|k: int| 1 <= k < i ==> #[trigger] r@[k] == q,
        decreases n - i,
    {
        proof {
            lemma_sum_push(r@, q);
            assert(q * (i + 1) == q * i + q) by (nonlinear_arith);
        }
        r.push(q);
        i = i + 1;
    }
    r
}

fn main() {}

} // verus!
