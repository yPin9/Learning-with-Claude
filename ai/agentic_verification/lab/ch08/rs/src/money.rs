// Ch 7 escape.rs 的延伸：型別全對、rustc 0 警告，語意有問題的四種寫法
use std::num::NonZeroU64;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Cents(i64);

// 1. 用 f64 乘匯率，再用 `as` 截斷（tabsplit B3 的 Rust 版）
fn convert(m: Cents, rate: f64) -> Cents {
    Cents((m.0 as f64 * rate) as i64)
}

// 2. 解析失敗就 panic
fn parse_cents(text: &str) -> Cents {
    Cents(text.parse::<i64>().unwrap())
}

// 3. 0 元轉帳：照 rustc 的 help 寫出來的 unwrap
fn transfer_amount(amt: u64) -> NonZeroU64 {
    NonZeroU64::new(amt).unwrap()
}

fn main() {
    println!("{:?}", convert(Cents(100), 0.29)); // 應該是 29
    println!("{:?}", parse_cents("1250"));
    println!("{}", transfer_amount(100));
    // 4. 除錯輸出留在程式裡
    dbg!(convert(Cents(1), 150.0));
}
