#![no_main]
// 預言：不准 panic；解析成功時每個參與者名字非空、前後沒有空白。
use libfuzzer_sys::fuzz_target;

fuzz_target!(|line: &str| {
    if let Ok(e) = tabsplit::parse_line(line) {
        for name in e.weights.keys() {
            assert!(!name.is_empty(), "empty participant name in {line:?}");
            assert_eq!(name.as_str(), name.trim(), "surrounding whitespace in {line:?}");
        }
    }
});
