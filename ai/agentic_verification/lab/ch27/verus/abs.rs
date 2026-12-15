use vstd::prelude::*;

verus! {

// 版本二：把「x 不是 i32::MIN」寫成前置條件，責任交給呼叫端。
fn abs(x: i32) -> (r: i32)
    requires
        x > i32::MIN,
    ensures
        r >= 0,
        r == x || r == -x,
{
    if x < 0 { -x } else { x }
}

fn main() {
    let a = abs(-7);
    assert(a == 7);
    // let b = abs(i32::MIN);   // 打開這行：precondition not satisfied
}

} // verus!
