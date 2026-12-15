//! tabsplit 的 settle 移植成 Rust，並修好 B5（雙方同時歸零時兩邊都前進）。
//! 規格：轉完後每人歸零；每筆金額 > 0；筆數 <= 非零淨額人數 - 1。

#[derive(Debug, PartialEq)]
pub struct Transfer {
    pub src: String,
    pub dst: String,
    pub minor: i64,
}

pub fn settle(balances: &[(&str, i64)]) -> Result<Vec<Transfer>, String> {
    if balances.iter().map(|(_, v)| v).sum::<i64>() != 0 {
        return Err("balances must sum to zero".to_string());
    }
    let mut creditors: Vec<(i64, &str)> =
        balances.iter().filter(|(_, v)| *v > 0).map(|(k, v)| (*v, *k)).collect();
    let mut debtors: Vec<(i64, &str)> =
        balances.iter().filter(|(_, v)| *v < 0).map(|(k, v)| (-*v, *k)).collect();
    creditors.sort_by(|a, b| b.cmp(a));
    debtors.sort_by(|a, b| b.cmp(a));
    let (mut i, mut j) = (0, 0);
    let mut out = Vec::new();
    while i < debtors.len() && j < creditors.len() {
        let amt = debtors[i].0.min(creditors[j].0);
        out.push(Transfer { src: debtors[i].1.into(), dst: creditors[j].1.into(), minor: amt });
        debtors[i].0 -= amt;
        creditors[j].0 -= amt;
        if debtors[i].0 == 0 {
            i += 1;
        }
        if creditors[j].0 == 0 {
            j += 1;
        }
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    // 把轉帳清單套回淨額，回傳轉完之後的淨額。
    fn apply(b: &[(&str, i64)], transfers: &[Transfer]) -> Vec<i64> {
        b.iter()
            .map(|(name, v)| {
                let paid: i64 = transfers.iter().filter(|t| t.src == *name).map(|t| t.minor).sum();
                let got: i64 = transfers.iter().filter(|t| t.dst == *name).map(|t| t.minor).sum();
                v + paid - got
            })
            .collect()
    }

    // 模仿 tabsplit 的 tests/test_settle.py：一組輸入、只驗歸零，外加一行同義反覆（B12）。
    #[test]
    fn balances_out() {
        let b = [("alice", 500), ("bob", -300), ("carol", -200)];
        let transfers = settle(&b).unwrap();
        assert!(apply(&b, &transfers).iter().all(|v| *v == 0));
        assert_eq!(transfers.len(), settle(&b).unwrap().len());
    }
}
