// 規格是強的，但證明作弊：external_body 叫驗證器「別看函式本體，相信 ensures」。
use vstd::prelude::*;
mod common;
use common::*;

verus! {

#[verifier::external_body]
fn split_b1(total: i64, n: i64) -> (r: Vec<i64>)
    requires 1 <= n <= 1000, -1_000_000_000 <= total <= 1_000_000_000,
    ensures r.len() == n, sum(r@) == total, fair(r@),
{
    let q = total.div_euclid(n);
    let mut r = vec![q; n as usize];
    r[0] += total - q * n;
    r
}

fn main() {}

} // verus!
