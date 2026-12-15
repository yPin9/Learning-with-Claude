// 沒有 Verus 的普通 Rust：同一個 abs 在 debug 與 release build 的行為。
fn abs(x: i32) -> i32 { if x < 0 { -x } else { x } }
fn main() { println!("{}", abs(std::hint::black_box(i32::MIN))); }
