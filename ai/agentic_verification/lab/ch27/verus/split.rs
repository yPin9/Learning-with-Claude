// 等權重的 allocate：total 分給 n 個人（tabsplit allocate 在權重全相同時的行為）。
use vstd::prelude::*;
mod common;
use common::*;

verus! {

// B1：零頭全給第一個人。規格只寫了長度與總和。
fn split_b1(total: i64, n: i64) -> (r: Vec<i64>)
    requires 1 <= n <= 1000, -1_000_000_000 <= total <= 1_000_000_000,
    ensures
        r.len() == n,
        sum(r@) == total,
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

// 修正版：前 rem 個人各多拿 1。規格多了 fair。
fn split_fixed(total: i64, n: i64) -> (r: Vec<i64>)
    requires 1 <= n <= 1000, -1_000_000_000 <= total <= 1_000_000_000,
    ensures
        r.len() == n,
        sum(r@) == total,
        fair(r@),
{
    let (q, rem) = floor_divmod(total, n);
    let mut r: Vec<i64> = Vec::new();
    let mut i: i64 = 0;
    while i < n
        invariant
            0 <= i <= n <= 1000,
            -1_000_000_000 <= q <= 1_000_000_000,
            0 <= rem < n,
            q * n + rem == total,
            r.len() == i,
            sum(r@) == q * i + (if i < rem { i } else { rem }),
            forall|k: int| 0 <= k < i ==> q <= #[trigger] r@[k] <= q + 1,
        decreases n - i,
    {
        let x = if i < rem { q + 1 } else { q };
        proof {
            lemma_sum_push(r@, x);
            assert(q * (i + 1) == q * i + q) by (nonlinear_arith);
        }
        r.push(x);
        i = i + 1;
    }
    r
}

} // verus!

// verus! 外面的程式碼不驗證，只編譯；拿來真的執行看看兩個版本的輸出
fn main() {
    for (t, n) in [(1001, 3), (-10, 3), (7, 4)] {
        println!("total={t:5} n={n}  b1={:?}  fixed={:?}", split_b1(t, n), split_fixed(t, n));
    }
}
