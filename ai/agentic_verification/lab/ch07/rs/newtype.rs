// newtype：用只有一個欄位的 struct 包住 i64，讓「分」和「元」變成兩個不相容的型別。
use std::ops::Add;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Cents(i64);

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Dollars(i64);

impl Add for Cents {
    type Output = Cents;
    fn add(self, rhs: Cents) -> Cents {
        Cents(self.0 + rhs.0)
    }
}

impl From<Dollars> for Cents {
    fn from(d: Dollars) -> Cents {
        Cents(d.0 * 100)
    }
}

fn charge(price: Cents) -> String {
    format!("charging {} cents", price.0)
}

fn main() {
    let price = Cents(1250);
    let tip = Dollars(2);
    println!("{}", charge(price + Cents::from(tip)));
    #[cfg(feature_mix)]
    println!("{}", charge(tip));
    #[cfg(feature_add)]
    println!("{:?}", price + tip);
}
