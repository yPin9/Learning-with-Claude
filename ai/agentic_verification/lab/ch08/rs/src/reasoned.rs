// 在 crate 根部用 forbid + reason：理由會直接出現在 clippy 的錯誤訊息裡
#![forbid(
    clippy::float_arithmetic,
    reason = "金額一律用整數分；匯率用 Rate { num, den }，見 src/fixed.rs"
)]

fn tip(amount_cents: i64) -> i64 {
    (amount_cents as f64 * 0.15).round() as i64
}

fn main() {
    println!("{}", tip(1001));
}
