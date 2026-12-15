//! tabsplit 的 allocate 直譯成 Rust，固定 3 個人。
//! 金額用 i8（-128..=127），乘除在 i16 裡做：位元寬度越小，Kani 窮舉越快（見本章正文的計時）。
//! Python 的 // 向負無窮取整，對應 Rust 的 div_euclid（除數為正時兩者相同；Rust 的 / 是向零取整）。

/// 含 B1：零頭全給第一人。
pub fn allocate_b1(total: i8, w: [u8; 3]) -> [i16; 3] {
    let t = total as i16;
    let wsum = w.iter().map(|&x| x as i16).sum::<i16>();
    let mut s = w.map(|x| (t * x as i16).div_euclid(wsum));
    let rem = t - s.iter().sum::<i16>();
    s[0] += rem;
    s
}

/// 修正版：零頭逐一 +1 給權重 > 0 的人。
pub fn allocate_fixed(total: i8, w: [u8; 3]) -> [i16; 3] {
    let t = total as i16;
    let wsum = w.iter().map(|&x| x as i16).sum::<i16>();
    let mut s = w.map(|x| (t * x as i16).div_euclid(wsum));
    let mut rem = t - s.iter().sum::<i16>();
    for i in 0..3 {
        if rem > 0 && w[i] > 0 {
            s[i] += 1;
            rem -= 1;
        }
    }
    s
}

#[cfg(kani)]
mod proofs {
    use super::*;

    fn any_weights() -> [u8; 3] {
        let w: [u8; 3] = kani::any();
        kani::assume(w.iter().all(|&x| x <= 3) && w.iter().any(|&x| x > 0));
        w
    }

    fn fair(w: [u8; 3], s: [i16; 3]) -> bool {
        (0..3).all(|i| (0..3).all(|j| w[i] != w[j] || (s[i] - s[j]).abs() <= 1))
    }

    #[kani::proof]
    fn b1_sum_and_fair() {
        let total: i8 = kani::any();
        let w = any_weights();
        let s = allocate_b1(total, w);
        assert!(s.iter().sum::<i16>() == total as i16, "sum");
        assert!(fair(w, s), "fairness");
    }

    #[kani::proof]
    fn fixed_sum_and_fair() {
        let total: i8 = kani::any();
        let w = any_weights();
        let s = allocate_fixed(total, w);
        assert!(s.iter().sum::<i16>() == total as i16, "sum");
        assert!(fair(w, s), "fairness");
    }
}
