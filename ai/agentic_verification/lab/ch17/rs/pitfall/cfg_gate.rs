// 踩雷示範：測試輔助函式與 cfg(all(test, ...)) 模組會不會被 cargo-mutants 突變？
pub fn double(x: i64) -> i64 {
    x * 2
}

// 測試輔助函式，卻寫在一般區塊（沒有 #[cfg(test)]）
pub fn all_zero(xs: &[i64]) -> bool {
    xs.iter().all(|v| *v == 0)
}

#[cfg(test)]
mod plain_tests {
    fn helper(x: i64) -> bool {
        x == 4
    }
    #[test]
    fn t() {
        assert!(helper(super::double(2)));
    }
}

#[cfg(all(test, feature = "strong"))]
mod gated_tests {
    fn helper(x: i64) -> bool {
        x == 4
    }
    #[test]
    fn t() {
        assert!(helper(super::double(2)));
    }
}
