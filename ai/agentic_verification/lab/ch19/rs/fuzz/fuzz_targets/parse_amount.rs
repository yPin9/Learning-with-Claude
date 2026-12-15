#![no_main]
// 預言只有一條：不准 panic（回傳 Err 是允許的失敗方式）。
use libfuzzer_sys::fuzz_target;

fuzz_target!(|text: &str| {
    let _ = tabsplit::parse_amount(text, "USD");
});
