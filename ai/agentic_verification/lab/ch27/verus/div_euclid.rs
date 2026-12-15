// 想直接用 Rust 的 div_euclid 對齊 spec 的歐幾里得除法：vstd 沒有它的規格。
use vstd::prelude::*;

verus! {

fn div(t: i64, n: i64) -> (q: i64)
    requires 1 <= n <= 1000, -1_000_000_000 <= t <= 1_000_000_000,
    ensures q == t / n,
{
    t.div_euclid(n)
}

fn main() {}

} // verus!
