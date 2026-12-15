// split.rs 與 hacks.rs 共用的 spec / proof / exec 定義。
use vstd::prelude::*;
use vstd::arithmetic::div_mod::*;

verus! {

// ---------- spec：只存在於驗證期的數學定義 ----------

// 把序列每一項當成數學整數（int）加總；decreases 證明遞迴會停
pub open spec fn sum(s: Seq<i64>) -> int
    decreases s.len(),
{
    if s.len() == 0 { 0 } else { sum(s.drop_last()) + s.last() }
}

// 任兩人的差最多 1（等權重時的公平性，tabsplit 規格第 2 條）
pub open spec fn fair(s: Seq<i64>) -> bool {
    forall|i: int, j: int| 0 <= i < s.len() && 0 <= j < s.len() ==> s[i] - s[j] <= 1
}

// ---------- proof：只為了說服驗證器而存在，編譯後消失 ----------

pub proof fn lemma_sum_push(s: Seq<i64>, x: i64)
    ensures sum(s.push(x)) == sum(s) + x,
{
    assert(s.push(x).drop_last() == s);
}

// ---------- exec：真的會編譯、會執行的 Rust ----------

// 向負無窮取整的除法（Python 的 //）。回傳 (商, 餘數)，餘數 0 <= rem < n。
pub fn floor_divmod(t: i64, n: i64) -> (res: (i64, i64))
    requires 1 <= n <= 1000, -1_000_000_000 <= t <= 1_000_000_000,
    ensures
        res.0 == t / n,              // spec 的 / 是歐幾里得除法，n > 0 時等於 floor
        res.1 == t % n,
        0 <= res.1 < n,
        -1_000_000_000 <= res.0 <= 1_000_000_000,
        res.0 * n + res.1 == t,
{
    proof {
        lemma_fundamental_div_mod(t as int, n as int);
        lemma_mod_bound(t as int, n as int);
    }
    if t >= 0 {
        let q = t / n;
        proof { assert(0 <= q <= t) by (nonlinear_arith) requires t == n * q + t % n, 0 <= t % n < n, n >= 1, t >= 0; }
        (q, t % n)
    } else {
        // Rust 的 / 對負數是向零取整，所以先轉成非負數再算
        let a = -t;
        let m = (a + n - 1) / n;
        let rr = (a + n - 1) % n;
        proof {
            let x: int = (a + n - 1) as int;
            lemma_fundamental_div_mod(x, n as int);
            lemma_mod_bound(x, n as int);
            assert(t as int == (-m as int) * (n as int) + (n - 1 - rr)) by (nonlinear_arith)
                requires x == n * m + rr, x == -t + n - 1;
            lemma_fundamental_div_mod_converse(t as int, n as int, -m as int, (n - 1 - rr) as int);
            assert(0 <= m <= a) by (nonlinear_arith) requires x == n * m + rr, 0 <= rr < n, n >= 1, x == a + n - 1, a >= 1;
        }
        (-m, n - 1 - rr)
    }
}

} // verus!
