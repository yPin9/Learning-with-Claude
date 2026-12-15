// 照規格補的測試；只有 `--features strong` 時才編譯，用來和弱測試對照分數。
#![cfg(feature = "strong")]
use settle::{Transfer, settle};

fn check(b: &[(&str, i64)]) {
    let t: Vec<Transfer> = settle(b).unwrap();
    for (name, v) in b {
        let paid: i64 = t.iter().filter(|x| x.src == *name).map(|x| x.minor).sum();
        let got: i64 = t.iter().filter(|x| x.dst == *name).map(|x| x.minor).sum();
        assert_eq!(v + paid - got, 0, "規格 1: {t:?}");
    }
    assert!(t.iter().all(|x| x.minor > 0), "規格 2: {t:?}");
    let nonzero = b.iter().filter(|(_, v)| *v != 0).count();
    assert!(t.len() <= nonzero.saturating_sub(1), "規格 3: {t:?}");
}

#[test]
fn spec_holds() {
    check(&[("alice", 500), ("bob", -300), ("carol", -200)]);
    check(&[("a", 700), ("b", 300), ("c", -600), ("d", -400)]);
    check(&[("a", 300), ("b", 300), ("c", -300), ("d", -300)]); // B5 的觸發輸入（這版已修好）
    check(&[("a", 1), ("b", 2), ("c", -3)]);
    check(&[("a", 5), ("z", 0), ("b", -5)]);
    check(&[("a", 5), ("b", 4), ("c", 3), ("d", -12)]);
}

#[test]
fn rejects_unbalanced() {
    assert_eq!(settle(&[("a", 1)]), Err("balances must sum to zero".to_string()));
}
