// 加強規格：B1 的實作不變，ensures 多一條 fair。
use vstd::prelude::*;
mod common;
use common::*;

verus! {

fn split_b1(total: i64, n: i64) -> (r: Vec<i64>)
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

// 具體反例：1001 分 3 人，B1 給出 [335, 333, 333]
proof fn b1_counterexample() {
    let s: Seq<i64> = seq![335i64, 333, 333];
    reveal_with_fuel(sum, 4);
    assert(s.drop_last().drop_last().drop_last() =~= Seq::<i64>::empty());
    assert(sum(s) == 1001);
    assert(!fair(s)) by { assert(s[0] - s[1] == 2); }
}

fn main() {}

} // verus!
