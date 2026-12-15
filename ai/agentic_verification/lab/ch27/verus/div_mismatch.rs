// 同一個 / 符號：exec 裡是 Rust 的向零取整，spec 裡是歐幾里得除法。
use vstd::prelude::*;

verus! {

fn div(t: i64, n: i64) -> (q: i64)
    requires 1 <= n <= 1000, -1_000_000_000 <= t <= 1_000_000_000,
    ensures q == t / n,
{
    t / n
}

fn main() {}

} // verus!
