// 把 cargo-mutants 回報 MISSED 的 mutant 和原版在有界範圍內窮舉比較（和 py/classify.py 同一套分類）。
// classify.sh 會把它放進 examples/，並把原版 lib.rs 複製成 examples/orig.rs。
#[path = "orig.rs"]
#[allow(dead_code)]
mod orig;
use std::panic;

type Out = Option<Vec<(String, String, i64)>>; // None = panic 或 Err

fn run_mut(b: &[(&str, i64)]) -> Out {
    panic::catch_unwind(|| settle::settle(b).ok().map(|v| v.into_iter().map(|t| (t.src, t.dst, t.minor)).collect()))
        .ok()
        .flatten()
}
fn run_orig(b: &[(&str, i64)]) -> Out {
    orig::settle(b).ok().map(|v| v.into_iter().map(|t| (t.src, t.dst, t.minor)).collect())
}
fn meets_spec(b: &[(&str, i64)], out: &Out) -> bool {
    let Some(t) = out else { return false };
    let balanced = b.iter().all(|(name, v)| {
        let paid: i64 = t.iter().filter(|x| x.0 == *name).map(|x| x.2).sum();
        let got: i64 = t.iter().filter(|x| x.1 == *name).map(|x| x.2).sum();
        v + paid - got == 0
    });
    let nonzero = b.iter().filter(|(_, v)| *v != 0).count();
    balanced && t.iter().all(|x| x.2 > 0) && t.len() <= nonzero.saturating_sub(1)
}

fn main() {
    panic::set_hook(Box::new(|_| {})); // mutant 的 panic 不要洗版
    let names = ["a", "b", "c", "d"];
    let mut inputs: Vec<Vec<(&str, i64)>> = Vec::new();
    for n in 2..=4usize {
        let mut vals = vec![-4i64; n];
        loop {
            if vals.iter().sum::<i64>() == 0 {
                inputs.push(names.iter().copied().zip(vals.iter().copied()).collect());
            }
            let mut k = 0;
            while k < n && vals[k] == 4 { vals[k] = -4; k += 1; }
            if k == n { break; }
            vals[k] += 1;
        }
    }
    let (mut same, mut bad) = (true, None);
    for b in &inputs {
        let (o, m) = (run_orig(b), run_mut(b));
        same &= o == m;
        if bad.is_none() && meets_spec(b, &o) && !meets_spec(b, &m) { bad = Some(b.clone()); }
    }
    let verdict = match (same, bad) {
        (true, _) => "equivalent".to_string(),
        (false, None) => "spec-equivalent".to_string(),
        (false, Some(b)) => format!("killable, e.g. {b:?}"),
    };
    println!("{} inputs: {verdict}", inputs.len());
}
