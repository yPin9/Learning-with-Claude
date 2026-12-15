// Rust 的型別系統擋不住的東西：語意上的錯誤只要型別對得上，照樣編譯通過。
use std::num::NonZeroU64;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Cents(i64);

// 用 float 乘匯率、再用 `as` 截斷。型別完全正確。
fn convert(m: Cents, rate: f64) -> Cents {
    Cents((m.0 as f64 * rate) as i64)
}

fn main() {
    println!("{:?}", convert(Cents(100), 0.29)); // 應該是 29
    println!("{}", (1e20_f64) as i64); // `as` 遇到超出範圍的浮點數會飽和，不會報錯
    // 照著編譯器的 help 寫：型別對了，執行時 panic
    let amount = NonZeroU64::new(0).unwrap();
    println!("{amount}");
}
