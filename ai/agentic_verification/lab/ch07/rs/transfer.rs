// 讓非法狀態無法表示：轉帳金額的型別是 NonZeroU64，「0 元轉帳」根本建不出來。
// 轉帳單沒有實作 Copy：執行一次就被「移走」，同一張單不能執行兩次。
use std::num::NonZeroU64;

#[derive(Debug)]
struct Transfer {
    src: String,
    dst: String,
    amount: NonZeroU64,
}

// tabsplit settle 的移植版（迴圈邏輯照抄原版，包括 B5）
fn settle(mut debtors: Vec<(u64, String)>, mut creditors: Vec<(u64, String)>) -> Vec<Transfer> {
    let mut out = Vec::new();
    let (mut i, mut j) = (0, 0);
    while i < debtors.len() && j < creditors.len() {
        let amt = debtors[i].0.min(creditors[j].0);
        // NonZeroU64::new 回傳 Option：0 會得到 None，型別逼我們決定怎麼處理
        if let Some(amount) = NonZeroU64::new(amt) {
            out.push(Transfer { src: debtors[i].1.clone(), dst: creditors[j].1.clone(), amount });
        }
        debtors[i].0 -= amt;
        creditors[j].0 -= amt;
        if debtors[i].0 == 0 {
            i += 1;
        } else if creditors[j].0 == 0 {
            j += 1;
        }
    }
    out
}

fn execute(t: Transfer) {
    println!("{} -> {}: {}", t.src, t.dst, t.amount);
}

fn main() {
    let debtors = vec![(100, "b".to_string()), (50, "d".to_string())];
    let creditors = vec![(100, "a".to_string()), (50, "c".to_string())];
    let transfers = settle(debtors, creditors);
    println!("{} transfers", transfers.len());
    for t in transfers {
        execute(t);
    }
    #[cfg(zero_literal)]
    let _bad = Transfer { src: "x".into(), dst: "y".into(), amount: 0 };
    #[cfg(twice)]
    {
        let t = Transfer { src: "x".into(), dst: "y".into(), amount: NonZeroU64::new(5).unwrap() };
        execute(t);
        execute(t);
    }
}
