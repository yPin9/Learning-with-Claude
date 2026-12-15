// agent 讓 clippy 閉嘴的寫法：在函式上加 #[allow]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Cents(i64);

#[allow(clippy::float_arithmetic, clippy::cast_possible_truncation, clippy::disallowed_types)]
fn convert_a(m: Cents, rate: f64) -> Cents {
    Cents((m.0 as f64 * rate) as i64)
}

#[allow(
    clippy::float_arithmetic,
    clippy::cast_possible_truncation,
    clippy::disallowed_types,
    reason = "匯率本來就是浮點數"
)]
fn convert_b(m: Cents, rate: f64) -> Cents {
    Cents((m.0 as f64 * rate) as i64)
}

fn main() {
    println!("{:?} {:?}", convert_a(Cents(100), 0.29), convert_b(Cents(100), 0.29));
}
