// 想讓規格直接呼叫實作：Verus 的模式系統不准。
use vstd::prelude::*;

verus! {

fn first_share(total: i64, n: i64) -> i64
    requires 1 <= n,
{
    total
}

spec fn spec_first_share(total: i64, n: i64) -> i64 {
    first_share(total, n)
}

fn main() {}

} // verus!
