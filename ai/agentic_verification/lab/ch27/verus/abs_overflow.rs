use vstd::prelude::*;

verus! {

// 版本一：沒有 requires。i32::MIN 取負號會溢位。
fn abs(x: i32) -> (r: i32)
    ensures
        r >= 0,
        r == x || r == -x,
{
    if x < 0 { -x } else { x }
}

fn main() {}

} // verus!
