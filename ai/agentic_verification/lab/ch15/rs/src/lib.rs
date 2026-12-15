//! tabsplit 的 allocate 移植到 Rust（照 Python 版逐行翻，連 B1 一起翻過來）。
//! Rust 的整數 `/` 向零取整，和 Python 的 `//` 不同（見 Ch 0）。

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

#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;

    proptest! {
        // 規格 1：總和不變
        #[test]
        fn total_preserved(total in -1_000_000i64..=1_000_000,
                           ws in prop::collection::vec(0u32..=10, 1..=50)) {
            prop_assume!(ws.iter().any(|&w| w > 0));
            let shares = allocate(total, &ws).unwrap();
            prop_assert_eq!(shares.iter().sum::<i64>(), total);
        }

        // 規格 2、3：權重相同的人最多差 1 個最小單位
        #[test]
        fn equal_weights_differ_by_at_most_one(total in -1_000_000i64..=1_000_000,
                                               ws in prop::collection::vec(0u32..=10, 1..=50)) {
            prop_assume!(ws.iter().any(|&w| w > 0));
            let shares = allocate(total, &ws).unwrap();
            for &w in &ws {
                let group: Vec<i64> = shares.iter().zip(&ws)
                    .filter(|(_, &wi)| wi == w).map(|(&s, _)| s).collect();
                let spread = group.iter().max().unwrap() - group.iter().min().unwrap();
                prop_assert!(spread <= 1, "weight {} got {:?}", w, group);
            }
        }
    }
}
