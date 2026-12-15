pub fn abs(x: i32) -> i32 { if x < 0 { -x } else { x } }
#[cfg(kani)]
#[kani::proof]
fn abs_nonneg() { let x: i32 = kani::any(); assert!(abs(x) >= 0); }
