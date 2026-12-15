//! Ch 25：用 Kani 對 tabsplit 的 Rust port 做 bounded model checking。
//!
//! - `allocate`：Ch 15 的 port（lab/ch15/rs/src/lib.rs）原封不動抄過來，連 B1 一起。
//! - `allocate_fixed`：修好 B1（向下取整 + 零頭逐一 +1）與乘法溢位（checked_mul）。
//! - `settle`：tabsplit settle.py 的 port，連 B5 一起。為了讓 Kani 在幾分鐘內跑完，
//!   改用固定大小陣列（最多 N 人）、名字換成索引、std 的 sort 換成插入排序。
//! - `settle_fixed`：雙方同時歸零時兩邊都前進。

pub fn allocate(total: i64, weights: &[u32]) -> Result<Vec<i64>, String> {
    let wsum: i64 = weights.iter().map(|&w| w as i64).sum();
    if weights.is_empty() || wsum == 0 {
        return Err("weights must be non-negative and not all zero".into());
    }
    let mut shares: Vec<i64> = weights.iter().map(|&w| total * w as i64 / wsum).collect();
    let remainder = total - shares.iter().sum::<i64>();
    shares[0] += remainder;
    Ok(shares)
}

pub fn allocate_fixed(total: i64, weights: &[u32]) -> Result<Vec<i64>, String> {
    let wsum: i64 = weights.iter().map(|&w| w as i64).sum();
    if weights.is_empty() || wsum == 0 {
        return Err("weights must be non-negative and not all zero".into());
    }
    let mut shares = Vec::with_capacity(weights.len());
    for &w in weights {
        let p = total.checked_mul(w as i64).ok_or("amount too large")?;
        shares.push(p.div_euclid(wsum)); // 向下取整（除數為正），零頭一定 >= 0
    }
    let mut remainder = total - shares.iter().sum::<i64>();
    for (s, &w) in shares.iter_mut().zip(weights) {
        if remainder == 0 {
            break;
        }
        if w > 0 {
            *s += 1;
            remainder -= 1;
        }
    }
    Ok(shares)
}

pub const N: usize = 4;
pub type Transfers = ([(usize, usize, i64); 2 * N], usize); // (轉帳, 筆數)

/// 由大到小的插入排序，取代 Python 的 sorted(..., reverse=True)。
fn sort_desc(v: &mut [(i64, usize)]) {
    for i in 1..v.len() {
        let mut j = i;
        while j > 0 && v[j - 1] < v[j] {
            v.swap(j - 1, j);
            j -= 1;
        }
    }
}

fn settle_impl(balances: &[i64; N], fixed: bool) -> Result<Transfers, String> {
    if balances.iter().sum::<i64>() != 0 {
        return Err("balances must sum to zero".into());
    }
    let (mut cred, mut nc) = ([(0i64, 0usize); N], 0);
    let (mut debt, mut nd) = ([(0i64, 0usize); N], 0);
    for k in 0..N {
        let v = balances[k];
        if v > 0 {
            cred[nc] = (v, k);
            nc += 1;
        }
        if v < 0 {
            debt[nd] = (-v, k);
            nd += 1;
        }
    }
    sort_desc(&mut cred[..nc]);
    sort_desc(&mut debt[..nd]);
    let mut out = [(0usize, 0usize, 0i64); 2 * N];
    let (mut m, mut i, mut j) = (0, 0, 0);
    while i < nd && j < nc {
        let (owe, d) = debt[i];
        let (due, c) = cred[j];
        let amt = owe.min(due);
        out[m] = (d, c, amt);
        m += 1;
        debt[i] = (owe - amt, d);
        cred[j] = (due - amt, c);
        if fixed {
            if debt[i].0 == 0 { i += 1; }
            if cred[j].0 == 0 { j += 1; }
        } else if debt[i].0 == 0 {
            i += 1; // B5：雙方同時歸零時只前進一邊
        } else if cred[j].0 == 0 {
            j += 1;
        }
    }
    Ok((out, m))
}

pub fn settle(balances: &[i64; N]) -> Result<Transfers, String> {
    settle_impl(balances, false)
}

pub fn settle_fixed(balances: &[i64; N]) -> Result<Transfers, String> {
    settle_impl(balances, true)
}

#[cfg(test)]
mod tests {
    use super::*;

    // Kani concrete playback 給的反例，改寫成一般的回歸測試（cargo test 可跑，不需要 Kani）
    #[test]
    fn b1_counterexample_from_kani() {
        let shares = allocate(-187912, &[3, 1, 3]).unwrap();
        assert_eq!(shares, vec![-80535, -26844, -80533]); // 權重 3 的兩人差 2
        let fixed = allocate_fixed(-187912, &[3, 1, 3]).unwrap();
        assert_eq!(fixed, vec![-80533, -26845, -80534]); // 同權重的兩人差 1
        // 修正版滿足 docstring（總和、同權重公平），但不按比例：權重 4 的人拿走全部
        assert_eq!(allocate_fixed(2, &[4, 1, 3]).unwrap(), vec![2, 0, 0]);
    }

    #[test]
    fn b5_counterexample_from_kani() {
        let (ts, m) = settle(&[-3, -1, 3, 1]).unwrap();
        assert!(ts[..m].iter().any(|t| t.2 == 0)); // 有一筆 0 元轉帳
        let (ts, m) = settle_fixed(&[-3, -1, 3, 1]).unwrap();
        assert!(ts[..m].iter().all(|t| t.2 > 0));
    }
}

#[cfg(kani)]
mod proofs {
    use super::*;

    /// 規格 2：權重相同的人最多差 1 個最小單位。
    fn fair(w: &[u32], s: &[i64]) -> bool {
        for i in 0..w.len() {
            for j in 0..w.len() {
                if w[i] == w[j] && s[i].abs_diff(s[j]) > 1 {
                    return false;
                }
            }
        }
        true
    }

    // ---- allocate：找問題 ----

    /// 沒有任何使用者斷言，只靠 Kani 自動加的檢查（溢位、除以零、越界）。
    #[kani::proof]
    #[kani::unwind(3)]
    fn alloc_no_panic() {
        let total: i64 = kani::any();
        let w: [u32; 1] = kani::any();
        let _ = allocate(total, &w);
    }

    #[kani::proof]
    #[kani::unwind(4)]
    fn alloc_b1_fair() {
        let total: i64 = kani::any();
        kani::assume(-1_000_000 <= total && total <= 1_000_000);
        let w: [u32; 3] = kani::any();
        kani::assume(w.iter().all(|&x| x <= 3));
        if let Ok(s) = allocate(total, &w) {
            assert!(fair(&w, &s), "fairness");
        }
    }

    // ---- allocate_fixed：證明（界限越寬越貴）----

    fn check_fixed(total: i64, w: &[u32]) {
        if let Ok(s) = allocate_fixed(total, w) {
            assert_eq!(s.iter().sum::<i64>(), total);
            assert!(fair(w, &s), "fairness");
        }
    }

    #[kani::proof]
    #[kani::unwind(4)]
    fn fixed_w111() {
        let total: i64 = kani::any();
        kani::assume(-1_000_000 <= total && total <= 1_000_000);
        check_fixed(total, &[1, 1, 1]);
    }

    #[kani::proof]
    #[kani::unwind(4)]
    fn fixed_w011() {
        let total: i64 = kani::any();
        kani::assume(-1_000_000 <= total && total <= 1_000_000);
        check_fixed(total, &[0, 1, 1]);
    }

    #[kani::proof]
    #[kani::unwind(4)]
    fn fixed_sym_small() {
        let total: i64 = kani::any();
        kani::assume(-100 <= total && total <= 100);
        let w: [u32; 3] = kani::any();
        kani::assume(w.iter().all(|&x| x <= 3));
        check_fixed(total, &w);
    }

    #[kani::proof]
    #[kani::unwind(4)]
    fn fixed_sym_wide() {
        let total: i64 = kani::any();
        kani::assume(-1_000_000 <= total && total <= 1_000_000);
        let w: [u32; 3] = kani::any();
        kani::assume(w.iter().all(|&x| x <= 3));
        check_fixed(total, &w);
    }

    // ---- settle ----

    fn any_balances() -> [i64; N] {
        let b: [i8; N] = kani::any();
        kani::assume(b.iter().all(|&x| -3 <= x && x <= 3));
        b.map(|x| x as i64)
    }

    #[kani::proof]
    #[kani::unwind(5)]
    fn settle_b5() {
        let b = any_balances();
        if let Ok((ts, m)) = settle(&b) {
            for k in 0..m {
                assert!(ts[k].2 > 0, "every transfer > 0");
            }
        }
    }

    #[kani::proof]
    #[kani::unwind(5)]
    fn settle_fixed_ok() {
        let b = any_balances();
        if let Ok((ts, m)) = settle_fixed(&b) {
            let mut after = b;
            for k in 0..m {
                let (d, c, amt) = ts[k];
                assert!(amt > 0, "every transfer > 0");
                after[d] += amt;
                after[c] -= amt;
            }
            assert!(after.iter().all(|&x| x == 0), "everyone settled");
        }
    }

    /// 同一個 harness，界限少 1。
    #[kani::proof]
    #[kani::unwind(4)]
    fn settle_fixed_unwind4() {
        let b = any_balances();
        if let Ok((ts, m)) = settle_fixed(&b) {
            for k in 0..m {
                assert!(ts[k].2 > 0, "every transfer > 0");
            }
        }
    }

    /// 假設寫錯（互相矛盾）：沒有任何輸入能走到斷言。
    #[kani::proof]
    #[kani::unwind(4)]
    fn vacuous() {
        let total: i64 = kani::any();
        kani::assume(total > 1_000 && total < -1_000); // 本意是 |total| > 1000，寫成了 &&
        let s = allocate(total, &[1, 1, 1]).unwrap();
        kani::cover!(true, "reached the assertion");
        assert!(fair(&[1, 1, 1], &s), "fairness");
    }
}
