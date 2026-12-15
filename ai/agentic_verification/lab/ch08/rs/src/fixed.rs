// money.rs 照 clippy 訊息改寫之後：匯率是分數，全程整數運算，四捨六入五成雙
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Cents(i64);

/// 1 單位來源幣別 = num / den 單位目標幣別（已換算成最小單位）
struct Rate {
    num: i64,
    den: i64, // 必須 > 0
}

fn convert(m: Cents, rate: &Rate) -> Option<Cents> {
    let p = m.0.checked_mul(rate.num)?; // 溢位時回傳 None，不默默截斷
    let (q, r) = (p / rate.den, p % rate.den);
    let twice = r.checked_abs()?.checked_mul(2)?;
    let away = twice > rate.den || (twice == rate.den && q % 2 != 0);
    Some(Cents(if away { q + p.signum() } else { q }))
}

fn main() {
    let r029 = Rate { num: 29, den: 100 }; // 0.29
    let r150 = Rate { num: 150, den: 100 }; // 1 美分 = 1.5 円（USD 兩位小數、JPY 零位）
    println!("{:?}", convert(Cents(100), &r029)); // 29
    println!("{:?}", convert(Cents(1), &r150)); // 1.5 -> 2（五成雙）
    println!("{:?}", convert(Cents(3), &r150)); // 4.5 -> 4（五成雙）
    println!("{:?}", convert(Cents(i64::MAX), &r150)); // 溢位
}
