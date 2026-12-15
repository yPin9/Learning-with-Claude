// 弱規格示範：每一個都讓錯的實作「驗證通過」。
use vstd::prelude::*;
mod common;
use common::*;

verus! {

// 弱規格 0：ensures true。空的 Vec 也過。
fn split_nothing(total: i64, n: i64) -> (r: Vec<i64>)
    requires 1 <= n <= 1000, -1_000_000_000 <= total <= 1_000_000_000,
    ensures true,
{
    Vec::new()
}

// 弱規格 1：只驗「形狀」。全部給 0 也過。
fn split_zeros(total: i64, n: i64) -> (r: Vec<i64>)
    requires 1 <= n <= 1000, -1_000_000_000 <= total <= 1_000_000_000,
    ensures r.len() == n,
{
    let mut r: Vec<i64> = Vec::new();
    let mut i: i64 = 0;
    while i < n
        invariant 0 <= i <= n, r.len() == i,
        decreases n - i,
    {
        r.push(0);
        i = i + 1;
    }
    r
}

// 弱規格 2：只驗總和。B1 過。見 split.rs 的 split_b1。

// 弱規格 3：規格與實作同源——把實作的演算法抄一遍當成規格。
pub open spec fn spec_split(total: int, n: int) -> Seq<i64> {
    Seq::new(n as nat, |k: int| if k == 0 { (total / n + total % n) as i64 } else { (total / n) as i64 })
}

fn split_b1_mirror(total: i64, n: i64) -> (r: Vec<i64>)
    requires 1 <= n <= 1000, -1_000_000_000 <= total <= 1_000_000_000,
    ensures r@ == spec_split(total as int, n as int),
{
    let (q, rem) = floor_divmod(total, n);
    let mut r: Vec<i64> = Vec::new();
    r.push(q + rem);
    let mut i: i64 = 1;
    while i < n
        invariant
            1 <= i <= n <= 1000,
            q == total / n,
            rem == total % n,
            -1_000_000_000 <= q <= 1_000_000_000,
            0 <= rem < n,
            r.len() == i,
            forall|k: int| 0 <= k < i ==> #[trigger] r@[k] == spec_split(total as int, n as int)[k],
        decreases n - i,
    {
        r.push(q);
        i = i + 1;
    }
    assert(r@ =~= spec_split(total as int, n as int));
    r
}

fn main() {}

} // verus!
