//! Python 版 tabsplit/parse.py 與 money.parse_amount 的 Rust 移植，逐行對應原本的結構。
use rust_decimal::Decimal;
use rust_decimal::prelude::ToPrimitive;
use std::collections::BTreeMap;
use std::str::FromStr;

#[derive(Debug, PartialEq)]
pub struct Money {
    pub minor: i64, // 以最小單位計，例如 USD 12.50 -> 1250
    pub currency: String,
}

#[derive(Debug, PartialEq)]
pub struct Expense {
    pub payer: String,
    pub amount: Money,
    pub weights: BTreeMap<String, i64>,
}

fn exponent(currency: &str) -> Option<u32> {
    match currency {
        "USD" | "EUR" => Some(2),
        "JPY" => Some(0),
        "KWD" => Some(3),
        _ => None,
    }
}

/// 對應 Python 的 Decimal(text) * 10**exp 再 int()。規格：失敗時回傳 Err，不可 panic。
pub fn parse_amount(text: &str, currency: &str) -> Result<Money, String> {
    let exp = exponent(currency).ok_or(format!("unknown currency: {currency}"))?;
    let d = Decimal::from_str(text).map_err(|_| format!("not a number: {text:?}"))?;
    let scaled = d * Decimal::from(10i64.pow(exp));
    let minor = scaled.trunc().to_i64().unwrap(); // 向零截斷，對應 Python 的 int()
    Ok(Money { minor, currency: currency.to_string() })
}

/// 解析 "alice paid 12.50 USD for alice,bob*2"。
pub fn parse_line(line: &str) -> Result<Expense, String> {
    let (head, tail) = line.split_once(" for ").unwrap_or((line, "")); // 對應 str.partition
    let f: Vec<&str> = head.split_whitespace().collect();
    let [payer, verb, amount, currency] = f[..] else {
        return Err(format!("expected 4 fields before 'for', got {}", f.len()));
    };
    if verb != "paid" {
        return Err(format!("expected 'paid', got {verb:?}"));
    }
    let mut weights = BTreeMap::new();
    for part in tail.split(',') {
        let (name, w) = part.split_once('*').unwrap_or((part, ""));
        let n: i64 = if w.is_empty() { 1 } else { w.parse().map_err(|_| format!("bad weight {w:?}"))? };
        *weights.entry(name.to_string()).or_insert(0) += n;
    }
    Ok(Expense { payer: payer.to_string(), amount: parse_amount(amount, currency)?, weights })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parse_basic() {
        let e = parse_line("alice paid 12.50 USD for alice,bob,carol").unwrap();
        assert_eq!(e.amount, Money { minor: 1250, currency: "USD".into() });
        assert_eq!(e.weights.len(), 3);
    }

    #[test]
    fn parse_weights() {
        let e = parse_line("bob paid 3000 JPY for alice*2,bob").unwrap();
        assert_eq!((e.weights["alice"], e.weights["bob"]), (2, 1));
    }
}
