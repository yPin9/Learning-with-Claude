# Ch 25 — Bounded model checking：Kani、CBMC

> **目標**：理解 bounded model checking（BMC，有界模型檢查）怎麼把「程式展開到界限 k」變成一條 SAT 公式，以及 unwinding assertion 為什麼是這個方法誠實與否的關鍵；能用 Kani 對 Rust 寫 harness（`kani::any`、`kani::assume`、`#[kani::unwind]`），實測在 tabsplit 的 Rust port 上找到 B1、B5 與一個 port 才有的整數溢位，用 concrete playback 把反例變成回歸測試，修正後拿到 `VERIFICATION:- SUCCESSFUL`，並說得出那個 SUCCESSFUL 的界限是什麼；能用 CBMC 直接驗 C，看懂界限不夠、檢查被關掉、假設寫錯時「成功」是怎麼騙人的。

> **環境**：Kani 0.68.0（內含 CBMC 6.11.0，預設 SAT solver 為 CaDiCaL，以 `cargo kani --help` 為準；Kani 綁定 `nightly-2026-08-21`，原因見 [Ch 0](./00-environment-setup.md)）、Rust stable 1.100.1（只跑 `cargo test`），macOS 26.6 arm64（10 核），2026-12-10 實跑。範例在 [`lab/ch25/`](./lab/ch25/)，`bash lab/ch25/run.sh` 重現本章每一段輸出，`FULL=1` 另跑一個會逾時的 harness。**計時條件**：寫作期間同一台機器上還有其他章節的 Kani、CBMC、Python 工作，load average 在 6–47 之間浮動（run.sh 每段開頭會印當下的值）；本章的秒數只能當量級，空閒機器上應該更快。反例的具體數值是 solver 找到的「某一個」解：原始碼與旗標不變時，寫作期間重跑結果相同；原始碼改一行（即使只改測試）或換旗標，B1、B5 的反例都換過。VERIFICATION 結論則不受影響。

## 為什麼需要這個？

[Ch 15](./15-property-based-testing.md) 的 PBT 在 B5 上很狼狽：seed 0–49 只抓到 10 次，CI profile 每次都漏。原因不是 property 寫錯，是**抽樣**：四個人、兩對淨額剛好互相抵銷，這種輸入在隨機產生器眼裡很稀有。[Ch 24](./24-smt-symbolic-execution.md) 的符號執行換了做法，把輸入當符號、一條路徑一條路徑問 Z3；路徑一多就爆炸。

Bounded model checking 走第三條路：**不挑路徑，把整個程式展開到某個界限，所有路徑一起編進一條公式**，問 SAT solver「有沒有一組輸入讓斷言為假」。有，就是反例；沒有，就是「在這個界限內，所有輸入都對」。

它的歷史比 agent 早很多。模型檢查（model checking）在 1980 年代用來驗硬體與協定，最早是逐一列舉狀態，狀態數一大就爆。1990 年代改用 BDD（binary decision diagram）表示狀態集合，Biere 等人 1999 年的論文說 BDD 式的符號模型檢查「can handle more than 10^20 states」，但 BDD 本身會爆、變數排序要人調。那篇論文的貢獻是**把 BDD 換成 SAT**：只看長度最多 k 的路徑，把轉移關係展開 k 次寫成命題公式；§2 的例子展開兩次，說明這條公式可滿足若且唯若原性質有長度 2 的反例。2004 年 Clarke、Kroening、Lerda 把同一招搬到 ANSI-C，做出 CBMC；AWS 開發的 Kani（第一篇論文發表於 2022 年）再把 Rust 接到 CBMC 上。

對 agent 產出的程式，BMC 有兩個特別合用的地方：**自動檢查不用寫**（整數溢位、陣列越界、除以零、無效指標，Kani/CBMC 預設全部加上，一行斷言都不寫也能先跑一次）；**結論是確定的**（同一份程式、同一版工具，SUCCESSFUL 就是 SUCCESSFUL，不會「這次 seed 運氣好」）。

代價是界限。BMC 的每一個 SUCCESSFUL 都附帶一句「在這個界限內」，本章大部分篇幅都在教你讀出那句話。

## 先建立直覺

把程式想成一張會繞圈的流程圖。BMC 做的事是把每個迴圈「攤平」k 次，變成一條沒有迴圈的長直線，再把整條直線翻成邏輯電路：

```
 原始程式                        展開 k=3 之後（每份迴圈本體前加一個 if）
 ─────────                       ──────────────────────────────────────
 i = 0                           i0 = 0
 while i < n:                    if i0 < n: body; i1 = i0+1
     body                          if i1 < n: body; i2 = i1+1
     i += 1                          if i2 < n: body; i3 = i2+1
 assert P                                assert !(i3 < n)   ← unwinding assertion
                                 assert P

 整條直線 ─▶ SSA ─▶ 位元級電路 ─▶ CNF ─▶ SAT solver
                                          │
                     ┌────────────────────┴────────────────────┐
                 SAT：一組輸入讓某個斷言為假          UNSAT：界限內沒有任何輸入
                 （= 反例，可以重播）                 能讓任何斷言為假
```

最後那行 `assert !(i3 < n)` 是整個方法的良心。它問：「有沒有輸入讓迴圈想跑第 4 圈？」有的話，k=3 不夠，「界限內都對」這句話涵蓋不到所有執行，工具必須說 FAILED。沒有這個斷言，展開到第 3 圈後被截斷的執行會**默默消失**，你拿到的 SUCCESSFUL 只是「跑得完 3 圈的那些輸入都對」。

> Ch 23 的「光譜」已經用一行 Kani harness 在 i8 的 allocate 翻譯上證過公平性；如果你沒讀過，先回看 [Ch 23 — Bounded model checking：Kani（Rust 翻譯）](./23-formal-methods-spectrum.md)。本章換成 Ch 15 那份真正的 `i64` port，看界限與位元寬度把成本推到哪裡。

## Kani 第一步：一行斷言都不寫

對象是 [Ch 15](./15-property-based-testing.md) 的 Rust port（`lab/ch15/rs/src/lib.rs`），原封不動抄到 `lab/ch25/rs/src/lib.rs`，連 B1 一起：

> **語法速讀（Rust）**：`fn f(total: i64, weights: &[u32]) -> Result<Vec<i64>, String>` 接一個 64 位元有號整數和一個 `u32` 切片的借用，回傳「成功時是 `Vec<i64>`、失敗時是 `String`」。`.iter().map(|&w| w as i64).sum()` 是迭代器串接：逐一取出、轉型、加總。`a * b / c` 中 Rust 的 `/` 對整數**向零取整**（Python 的 `//` 向負無窮）。`shares[0] += x` 改第一個元素。`#[cfg(kani)] mod proofs { ... }` 只在 Kani 編譯時存在；`#[kani::proof]` 標記一個證明 harness；`let w: [u32; 1] = kani::any();` 宣告「任意一個長度 1 的 `u32` 陣列」，Kani 把它當符號，所有 2³² 種值一起考慮；`#[kani::unwind(3)]` 是這個 harness 的迴圈展開界限；`let _ = f(...)` 呼叫但丟掉回傳值。

```rust
pub fn allocate(total: i64, weights: &[u32]) -> Result<Vec<i64>, String> {
    let wsum: i64 = weights.iter().map(|&w| w as i64).sum();
    if weights.is_empty() || wsum == 0 {
        return Err("weights must be non-negative and not all zero".into());
    }
    let mut shares: Vec<i64> = weights.iter().map(|&w| total * w as i64 / wsum).collect();
    let remainder = total - shares.iter().sum::<i64>();
    shares[0] += remainder;
    Ok(shares)
}

#[kani::proof]
#[kani::unwind(3)]
fn alloc_no_panic() {
    let total: i64 = kani::any();
    let w: [u32; 1] = kani::any();
    let _ = allocate(total, &w);
}
```

harness 裡沒有 `assert!`。我們只問 Kani：「對所有 `total` 和所有單人權重，`allocate` 會不會 panic？」

> **語法速讀（shell）**：`cargo kani` 編譯 crate 裡所有 harness 並逐一驗證；`--harness 名字 --exact` 只跑完整名稱相符的那一個。`-Z concrete-playback` 打開實驗功能，`--concrete-playback=print` 把反例印成一個 Rust 單元測試。

```
$ cargo kani --harness proofs::alloc_no_panic --exact -Z concrete-playback --concrete-playback=print
...
 ** 1 of 504 failed (6 unreachable)
Failed Checks: attempt to multiply with overflow
VERIFICATION:- FAILED
Verification Time: 10.310729s
...
    let concrete_vals: Vec<Vec<u8>> = vec![
        // -4622947272261115891
        vec![13, 224, 131, 5, 243, 253, 215, 191],
        // 134225920
        vec![0, 32, 0, 8],
```

`total * w as i64` 在 `total ≈ −4.6×10¹⁸`、`w ≈ 1.3×10⁸` 時超出 i64。Python 的 `int` 沒有上限，所以**原版 tabsplit 沒有這個 bug**，它是翻譯成 Rust 才出現的。agent 跨語言移植時常犯這類錯：演算法照抄，數值模型悄悄換了。Kani 文件〈Failures that Kani can spot〉與 ICSE-SEIP 2022 論文 §3.1.1 都把算術溢位列為預設檢查，不需要寫斷言。

每個 `vec![...]` 是一個輸入的位元組（little-endian），上面的註解是人看的值。concrete playback 的限制在官方頁面寫得很清楚：實驗功能、**同一個 harness 有多個斷言失敗時不支援**、產生和重播要用同一版 Kani。所以本章每個找 bug 的 harness 只放一條性質。

## 抓 B1：公平性要你自己寫

溢位是 Kani 自己會找的；B1 是規格問題，Kani 不知道「同權重最多差 1」，要寫成斷言。這次把輸入收窄：三個人，`total` 在 ±1,000,000，每個權重 0–3。

> **語法速讀（Rust）**：`kani::assume(條件)` 把不滿足條件的輸入**排除**在外（不是檢查，是過濾）。`w.iter().all(|&x| x <= 3)` 檢查每個元素都 ≤ 3。`a.abs_diff(b)` 回傳兩數差的絕對值（無號，不會溢位）。`if let Ok(s) = ... { }` 只在成功時進入區塊。

```rust
fn fair(w: &[u32], s: &[i64]) -> bool {
    for i in 0..w.len() { for j in 0..w.len() {
        if w[i] == w[j] && s[i].abs_diff(s[j]) > 1 { return false; }
    }}
    true
}

#[kani::proof]
#[kani::unwind(4)]
fn alloc_b1_fair() {
    let total: i64 = kani::any();
    kani::assume(-1_000_000 <= total && total <= 1_000_000);
    let w: [u32; 3] = kani::any();
    kani::assume(w.iter().all(|&x| x <= 3));
    if let Ok(s) = allocate(total, &w) { assert!(fair(&w, &s), "fairness"); }
}
```

```
$ cargo kani --harness proofs::alloc_b1_fair --exact -Z concrete-playback --concrete-playback=print
...
 ** 1 of 590 failed (6 unreachable)
Failed Checks: "fairness"
VERIFICATION:- FAILED
Verification Time: 37.807182s
...
        // -43691
        vec![85, 85, 255, 255, 255, 255, 255, 255],
        // 3
        vec![3, 0, 0, 0],
        // 3
        vec![3, 0, 0, 0],
        // 3
        vec![3, 0, 0, 0],
```

驗算：`wsum = 9`；`-43691×3/9` 向零取整得 `-14563`，三份加起來 `-43689`，零頭 `-2` 全給第一人，結果 `[-14565, -14563, -14563]`，同權重差 2。寫作途中原始碼還沒定稿時，同一個 harness 給過另一組見證 `total=-187912, w=[3,1,3]` → `[-80535, -26844, -80533]`（兩個權重 3 的人差 2）。

這個反例**不是最小的**。Hypothesis 在 Ch 15 每次都縮到 `(-1,[1,1,1])`；Kani 給的是 SAT solver 碰巧找到的那組解，數字又大又亂。BMC 沒有 shrinking，要最小反例得自己加 `assume` 再跑（例如 `total` 限制在 ±10），或把反例丟回 PBT 去縮。

把反例改寫成一般的單元測試，讓它在沒有 Kani 的 CI 上也能跑（`lab/ch25/rs/src/lib.rs` 的 `tests` 模組，寫死的是較早那組）：

```rust
#[test]
fn b1_counterexample_from_kani() {
    let shares = allocate(-187912, &[3, 1, 3]).unwrap();
    assert_eq!(shares, vec![-80535, -26844, -80533]); // 權重 3 的兩人差 2
}
```

```
$ cargo test -q
test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
```

這個測試斷言的是**目前的錯誤行為**（characterization test，見 [Ch 13](./13-snapshot-characterization.md)），修好之後要改成斷言公平性。Kani 也有官方路線（本章**未實測**）：依官方文件，`--concrete-playback=inplace` 會把產生的測試直接插進原始碼，再用 `cargo kani playback -Z concrete-playback` 重播；它依賴 Kani 的函式庫，我們選手寫是為了讓回歸測試只依賴 stable `cargo test`。

## 修正後：SUCCESSFUL，但界限是什麼

修法兩件事：乘法用 `checked_mul`，溢位時回傳錯誤；除法改成向下取整的 `div_euclid`，零頭（一定 ≥ 0）從前面開始，每個權重 > 0 的人 +1。

> **語法速讀（Rust）**：`total.checked_mul(x)` 溢位時回傳 `None`，`.ok_or("...")?` 把 `None` 變成 `Err` 並提早回傳。`p.div_euclid(n)` 是歐幾里得除法，除數為正時等於向下取整。`for (s, &w) in shares.iter_mut().zip(weights)` 同時走過「可修改的 share」與權重；`*s += 1` 透過可變參照改值。

```rust
for &w in weights {
    let p = total.checked_mul(w as i64).ok_or("amount too large")?;
    shares.push(p.div_euclid(wsum));
}
let mut remainder = total - shares.iter().sum::<i64>();
for (s, &w) in shares.iter_mut().zip(weights) {
    if remainder == 0 { break; }
    if w > 0 { *s += 1; remainder -= 1; }
}
```

修正版用同一條 `fair` 加上「總和不變」，在不同界限下跑：

| harness | 人數 | `total` 範圍 | 權重 | 結果 | Verification Time |
|---|---|---|---|---|---|
| `fixed_w011` | 3 | ±1,000,000 | 固定 `[0,1,1]` | SUCCESSFUL | 5.3 秒 |
| `fixed_w111` | 3 | ±1,000,000 | 固定 `[1,1,1]` | SUCCESSFUL | 38.6 秒 |
| `fixed_sym_small` | 3 | ±100 | 符號，各 0–3 | SUCCESSFUL | 24.9 秒 |
| `fixed_sym_wide` | 3 | ±1,000,000 | 符號，各 0–3 | 120 秒逾時（`FULL=1`） | — |

```
$ cargo kani --harness proofs::fixed_sym_small --exact
...
 ** 0 of 610 failed (7 unreachable)
VERIFICATION:- SUCCESSFUL
Verification Time: 24.889008s
```

`610` 是 Kani 自動加的檢查（溢位、越界、`unwrap`、除以零……）加上我們的兩個斷言；`7 unreachable` 是在這個 harness 的輸入範圍內根本走不到的檢查（Kani 在完整輸出裡逐條標 `UNREACHABLE`）。

這張表要讀成：**「3 個人、總額 ±100、權重 0–3 時，修正版的總和與公平性對所有輸入成立」**。不是「allocate 正確」。`fixed_sym_wide` 與 `fixed_sym_small` 差別只在 `total` 的範圍，一個 25–40 秒證完（兩次量測）、一個兩分鐘內證不完（寫作期間另有 150 秒、300 秒逾時各一次，一次性觀察，未收進 run.sh）。為什麼？下一節。

還要再打一個折扣：Kani 證的是 docstring 寫下的兩條規格（總和不變、同權重最多差 1），不是「分得合理」。這個修法**不按比例**：`allocate_fixed(2, [4,1,3])` 得 `[2,0,0]`（`tests` 模組有這條），規格全部滿足。按比例的最大餘數法（largest remainder）也滿足同樣的規格，Kani 分不出兩者，所以這裡的修法只是「一個能通過證明的修法」，不是唯一正確的修法。規格寫漏了什麼、怎麼審，見 [Ch 27](./27-verus-lean-spec-hacking.md)。

## 底層機制：從 Rust 到 SAT

```
 Rust 原始碼
    │  rustc 前端（借用檢查、單型化）
    ▼
 MIR（Mid-level IR，保留 Rust 型別資訊）
    │  kani-compiler：rustc 的另一個 codegen 後端
    ▼
 goto-program（CBMC 的 C-like 中介碼）＋ 自動插入的檢查
    │  CBMC symex：展開迴圈到 unwind 界限、函式內聯、轉成 SSA
    ▼
 位元向量方程式  C（約束）∧ ¬P（性質的否定）
    │  bit-blasting：每個 i64 變 64 個布林變數，乘除變成電路
    ▼
 CNF ──▶ CaDiCaL ──▶ SAT（反例）/ UNSAT（界限內成立）
```

- **Kani 在 MIR 這層接手**。VanHattum 等人的 ICSE-SEIP 2022 論文 §3.1 說 Kani 是 rustc 的 codegen 後端，把 MIR 翻成 Goto-C 再交給 CBMC；選 MIR 不選 LLVM IR 是因為 MIR 還保留 trait 等型別資訊（論文用它限制函式指標的可能目標，Firecracker 的一個 harness 因此從四小時跑不完變成 16 分鐘）。同一段說當時預設 solver 是 MiniSat；Kani 0.68 的 `--help` 寫的是 CaDiCaL，換過了。
- **CBMC 的五個步驟**來自 Clarke、Kroening、Lerda 2004 §2.1：把副作用、`break`/`continue`、`for` 改寫成 `while` 與 `goto`；把 `while` 本體複製 n 次，每份用同一個條件包一個 `if`；「After the last copy, an assertion is added that assures that the program never requires more iterations」，論文直接稱它 unwinding assertion；遞迴同樣展開；最後轉成 SSA，得到約束 C 與性質 P，把 `C ∧ ¬P` 轉成 CNF 交給 SAT solver。
- **為什麼 Kani 的 SUCCESSFUL 可信**：ICSE-SEIP 2022 §3.1.1 說 CBMC 預設在界限處插入 `assume(false)`（截斷），Kani 打開 unwinding assertions，代價是界限給不出來時會「incomplete」，換來「soundness for all cases where Kani returns SUCCESS」。

位元寬度為什麼這麼貴：加法在電路裡是一串進位，大小和寬度成正比；乘法與除法是陣列電路，大約和寬度的平方成正比。`total * w / wsum` 在 i64 上是一個 64×64 乘法接一個 64 位元除法器，每個人一份。證明「沒有反例」等於要 solver 窮盡這些電路的所有內部組合。`kani::assume(-100 <= total && total <= 100)` 並**不會**讓電路變窄（還是 64 位元）；它為什麼快很多，我們的推測（未量測）是高位元幾乎都被約束住，solver 的搜尋空間跟著塌縮。Ch 23 走的是另一條路：直接把型別換成 i8/i16，電路本身變窄，修正版 7 秒證完；代價是驗的已經不是 i64 那份程式。

這些量級可以實際看到。`cargo kani --verbose` 會印出 CBMC 的統計；下一節的 `settle` 只有四十行、沒有任何乘除，展開後是：

```
$ cargo kani --harness proofs::settle_b5 --exact --verbose ...（節錄 CBMC 統計）
Runtime Symex: 8.27369s
size of program expression: 139588 steps
4748158 variables, 15013167 clauses
```

約 475 萬個布林變數、1500 萬個子句（clause；寫作時另一份沒有 `fixed` 參數的實驗版本約 208 萬、880 萬，一次性觀察）。我們的推測（未逐項量測）是：四個人的陣列、兩次插入排序、一個 `while` 迴圈，每個展開分支的合流點都要對整個陣列做一次 if-then-else。這是 BMC 和[符號執行的路徑爆炸](../../security/symex_taint/03-path-explosion.md)對稱的代價：符號執行把路徑分開所以路徑數爆炸，BMC 把路徑合併所以公式爆炸。

## 界限：unwind 與 unwinding assertion

`settle` 的 port 有幾個為了 Kani 做的改動（在 tabsplit 那節列出差異）：最多 `N = 4` 人、名字換成索引、`Vec` 換成固定大小陣列、std 的排序換成插入排序。最初兩個用 `Vec` 的版本（std 的 `sort_by`、手寫插入排序各一）都在 200 秒逾時（一次性觀察，未收進 run.sh），換成陣列之後才進入幾分鐘的量級。

> **語法速讀（Rust）**：`[(i64, usize); N]` 是 N 個 tuple 的陣列；`const N: usize = 4` 是編譯期常數。`b.map(|x| x as i64)` 對陣列每個元素套用閉包。`kani::any::<[i8; N]>()` 產生任意的 i8 陣列，再轉成 i64：這是「結構上收窄」，值域本來就只有 −128..127。

```rust
fn any_balances() -> [i64; N] {
    let b: [i8; N] = kani::any();
    kani::assume(b.iter().all(|&x| -3 <= x && x <= 3));
    b.map(|x| x as i64)
}

#[kani::proof]
#[kani::unwind(5)]
fn settle_b5() {
    let b = any_balances();
    if let Ok((ts, m)) = settle(&b) {
        for k in 0..m { assert!(ts[k].2 > 0, "every transfer > 0"); }
    }
}
```

```
$ cargo kani --harness proofs::settle_b5 --exact -Z concrete-playback --concrete-playback=print
...
 ** 1 of 594 failed (12 unreachable)
Failed Checks: "every transfer > 0"
VERIFICATION:- FAILED
Verification Time: 118.52199s
...
        // 3
        vec![3],
        // 1
        vec![1],
        // -1
        vec![255],
        // -3
        vec![253],
```

淨額 `[3, 1, -1, -3]`：第 3 人付第 0 人 3 元，兩人同時歸零，程式只前進債務人那一邊；下一輪拿到已歸零的債權人，產生一筆 0 元轉帳。原始碼定稿前給過 `[-3, -1, 3, 1]`、`[-3, 3, 2, -2]`，同樣的 bug、不同的解：見證會隨程式變動，所以 `tests` 模組把其中一組寫死。PBT 要 seed 運氣、Kani 一次就給：**只要 B5 在「4 人、淨額 −3..3」這個界限內存在，它一定找得到**。

為什麼是 `unwind(5)`？Kani 文件〈Loops, unwinding, and bounds〉的規則是界限要比迴圈的實際圈數**多 1**（最後一次是「檢查條件為假、跳出」）。`settle` 裡最長的迴圈是 `for k in 0..N`（4 圈）和 `while i < nd && j < nc`（修正版每圈至少前進一邊，最多 4 圈），所以是 5。少給一圈：

```
$ cargo kani --harness proofs::settle_fixed_unwind4 --exact
...
 ** 1 of 591 failed (590 undetermined)
Failed Checks: unwinding assertion loop 0
VERIFICATION:- FAILED
Verification Time: 0.62185055s
```

注意 `590 undetermined`：界限不夠時，Kani 不對其他檢查下結論。這是正確的行為：既然有執行被截斷，「其他檢查都過」這句話就沒有意義。給足界限之後，修正版（雙方同時歸零時兩邊都前進）連「轉完每人歸零」一起證過：

```
$ cargo kani --harness proofs::settle_fixed_ok --exact
...
 ** 0 of 645 failed (12 unreachable)
VERIFICATION:- SUCCESSFUL
Verification Time: 67.00341s
```

不寫 `#[kani::unwind]` 會怎樣？對 `for k in 0..N` 這種常數次數的迴圈，CBMC 能自己算出何時停；對 `while i < nd && j < nc` 這種由符號值決定的迴圈，它會一直展開下去；Kani 文件的描述是不會終止、也不會給出結果。下一節在 CBMC 上直接看這個現象。

## CBMC 直接驗 C

Kani 之外，CBMC 本身就是一個 C 的 bounded model checker；它的訓練網站〈CBMC projects〉列出 aws-c-common、s2n-tls 與多個 FreeRTOS 函式庫都有 CBMC 證明。我們寫一個 C 版的平分函式，刻意留兩個 bug：迴圈條件多寫一格（`<=`）、負數總額的零頭沒處理（C 的 `/` 和 `%` 向零取整，`total < 0` 時 `rem ≤ 0`）。

> **語法速讀（C）**：`#include <stdint.h>` 引入固定寬度整數型別 `int32_t`、`int64_t`。`void f(int32_t *out)` 接一個指向整數的指標，`out[i]` 等於 `*(out + i)`，C 不檢查 `i` 有沒有超出配置的大小。`malloc(sizeof(int32_t) * n)` 在 heap 配置 n 格，失敗回傳 `NULL`；`free` 歸還。`#ifndef FIXED ... #else ... #endif` 是前處理器條件編譯，`cbmc -DFIXED` 會選後半段。`c ? a : b` 是條件運算式。CBMC 專用：沒有初始值的區域變數是「任意值」（nondet）；`__CPROVER_assume(條件)` 排除不滿足的輸入；`__CPROVER_assert(條件, "名稱")` 是要證明的性質。

```c
#define MAXN 4

void split(int32_t total, int32_t n, int32_t *out) {
    int32_t base = total / n;   /* C 的 / 向零取整 */
    int32_t rem = total % n;    /* 所以 total < 0 時 rem <= 0 */
#ifndef FIXED
    for (int32_t i = 0; i <= n; i++) {          /* bug 1：應該是 i < n */
        out[i] = base + (i < rem ? 1 : 0);      /* bug 2：rem < 0 時一個都不補 */
    }
#else
    ...（修正版：rem < 0 時 base -= 1、rem += n，迴圈改 i < n）
#endif
}

void harness_heap(void) {
    int32_t total, n;
    __CPROVER_assume(1 <= n && n <= MAXN);
    int32_t *out = malloc(sizeof(int32_t) * n);   /* 剛好 n 格 */
    if (out == NULL) return;
    split(total, n, out);
    free(out);
}
```

檔案裡另有一個 `harness_array`（多開一格的陣列，讓 bug 1 不越界，檢查總和與公平性），`--function` 指定從哪個 harness 開始。**先不給界限：**`n` 是符號，迴圈次數不是常數，CBMC 會一直展開：

> **語法速讀（shell）**：`perl -e 'alarm shift; exec @ARGV' 10 指令` 是 macOS 上沒有 `timeout` 指令時的替代：設 10 秒鬧鐘後把自己換成那個指令，時間到由 SIGALRM 終止（結束碼 142 = 128 + 14）。`--verbosity 9` 讓 CBMC 印出每次展開。

```
# run.sh 第 9 節：perl ... 10 cbmc split.c --function harness_heap --verbosity 9，再數展開次數
exit: 142（142 = 128 + 14，被 SIGALRM 中止）
展開次數：1889
Unwinding loop split.0 iteration 1889 file split.c line 13 f
```

10 秒內展開了 1889 次（另一次 2629 次，看機器負載），沒有要停的意思。

預設輸出（不加 `--verbosity`）只停在 `Starting Bounded Model Checking`，看起來像當掉。**給界限**，從小到大：

```
$ cbmc split.c --function harness_heap --unwind 5
[split.unwind.0] line 13 unwinding assertion loop 0: FAILURE
[split.pointer_dereference.5] line 14 dereference failure: pointer outside object bounds in out[(signed long int)i]: FAILURE
** 2 of 33 failed (3 iterations)
VERIFICATION FAILED
$ cbmc split.c --function harness_heap --unwind 6
[split.unwind.0] line 13 unwinding assertion loop 0: SUCCESS
[split.pointer_dereference.5] line 14 dereference failure: pointer outside object bounds in out[(signed long int)i]: FAILURE
** 1 of 33 failed (2 iterations)
VERIFICATION FAILED
```

`n` 最多 4，照「圈數 + 1」應該 5 就夠，為什麼 5 還不夠？因為 `i <= n` 讓迴圈跑 `n + 1` 圈。**unwinding assertion 失敗本身就是 bug 1 的徵兆**：你根據規格算出的界限，被程式多跑的那一圈打破了。給到 6，unwinding assertion 過了，剩下的就是真正的越界寫入：`out[n]` 寫出 `malloc` 配置的範圍，這是 `--pointer-check` 抓的。

另一個 harness 抓 bug 2，`--trace` 印出反例的完整執行（節錄）：

```
$ cbmc split.c --function harness_array --unwind 6 --trace   # run.sh 篩選過的輸出
[harness_array.assertion.2] line 35 sum preserved: FAILURE
** 1 of 26 failed (2 iterations)
VERIFICATION FAILED
  total=-1073737729
  n=2
  sum=0l
  sum=-536868864l
  sum=-1073737728l
```

`-1073737729 / 2` 向零取整得 `-536868864`，`rem = -1` 被忽略，兩份加起來少了 1。修正版（`-DFIXED`）：

```
$ cbmc split.c -DFIXED --function harness_array --unwind 5
[harness_array.unwind.0] line 31 unwinding assertion loop 0: SUCCESS
[split.unwind.0] line 18 unwinding assertion loop 0: SUCCESS
** 0 of 28 failed (1 iterations)
VERIFICATION SUCCESSFUL
$ cbmc split.c -DFIXED --function harness_array --unwind 4
[harness_array.unwind.0] line 31 unwinding assertion loop 0: SUCCESS
[split.unwind.0] line 18 unwinding assertion loop 0: FAILURE
** 1 of 28 failed (2 iterations)
VERIFICATION FAILED
```

修好之後，5 剛好夠（4 圈 + 1），4 不夠。這兩行並排，就是「界限」這個詞的全部意思。

### 檢查是旗標，旗標可以關

很多教學會叫你加上 `--bounds-check --pointer-check`。在 CBMC 6.11 的 `cbmc --help` 裡，這兩個旗標後面都標著 `(default on)`，另有 `--no-bounds-check`、`--no-pointer-check`；CHANGELOG 顯示這是 6.0.0 的改動（「Enable default analysis flags for CBMC version 6.0+」、「Add support for a `--no-unwinding-assertions` flag」、goto-instrument 預設開啟 unwinding assertions）。舊文件、舊部落格裡「記得加 `--bounds-check`」的寫法來自 5.x 時代。明確寫出來沒有壞處，結果相同；關掉就不一樣了：

```
$ cbmc split.c --function harness_heap --unwind 6 --no-pointer-check
[split.unwind.0] line 13 unwinding assertion loop 0: SUCCESS
** 0 of 27 failed (1 iterations)
VERIFICATION SUCCESSFUL
$ cbmc split.c --function harness_array --unwind 2 --no-unwinding-assertions
** 0 of 24 failed (1 iterations)
VERIFICATION SUCCESSFUL
```

兩個都是有 bug 的程式，兩個都 SUCCESSFUL。第二個更陰險：我們在 `/tmp` 的副本裡 `split()` 呼叫之後插一行 `__CPROVER_assert(0, "reached")`，它「失敗」就代表有執行走到那裡：

```
== 有 bug 的版本，--unwind 2 --no-unwinding-assertions
[harness_array.assertion.1] line 30 reached: SUCCESS
VERIFICATION SUCCESSFUL
== -DFIXED，--unwind 2 --no-unwinding-assertions
[harness_array.assertion.1] line 30 reached: FAILURE
  n=1
VERIFICATION FAILED
```

有 bug 的版本裡，`i <= n` 讓每個 `n ≥ 1` 都至少要 2 圈加 1 次檢查，`--unwind 2` 把**所有**執行都截斷了，後面的斷言一個都沒被檢查，SUCCESSFUL 是空洞的（vacuous）。修正版只有 `n = 1` 那條路活下來，所以它的 SUCCESSFUL 也只涵蓋一個人。這就是 Clarke 2004 說 unwinding assertions「are crucial for our approach」的原因，也是 agent 會拿來「讓驗證通過」的旗標：在 CI 裡看到 `--no-unwinding-assertions`、`--no-*-check`、`--unwind 1`，要當成和 `# type: ignore` 一樣的消音來審；[Ch 41](./41-ci-layered-gates.md) 設計 CI gate 時可以把這些旗標列進禁止清單。

## 假設寫錯：Kani 的空洞成功

Kani 這邊的同類陷阱是 `kani::assume`。`vacuous` harness 想排除小金額，把 `|total| > 1000` 寫成了 `total > 1_000 && total < -1_000`：

```rust
kani::assume(total > 1_000 && total < -1_000); // 本意是 |total| > 1000，寫成了 &&
let s = allocate(total, &[1, 1, 1]).unwrap();
kani::cover!(true, "reached the assertion");
assert!(fair(&[1, 1, 1], &s), "fairness");
```

```
$ cargo kani --harness proofs::vacuous --exact --output-format terse
VERIFICATION RESULT:
 ** 0 of 534 failed (31 unreachable)
 ** 0 of 1 cover properties satisfied (1 unreachable)
VERIFICATION:- SUCCESSFUL
```

斷言根本走不到，結果照樣 SUCCESSFUL；唯一的線索是 `0 of 1 cover properties satisfied`。`kani::cover!(條件, "名稱")` 問的是反方向的問題：「有沒有輸入能讓這裡為真？」它回報 SATISFIED 或 UNSATISFIABLE，不影響 harness 成敗。在每個 harness 的斷言前放一個 `cover!(true, ...)`，是確認「我的假設沒有把所有輸入都排除掉」最便宜的做法。agent 寫的 harness 特別需要這一行：讓證明通過最省力的方法就是把 `assume` 寫得更強（[Ch 27](./27-verus-lean-spec-hacking.md) 會專門處理這類規格作弊）。

## 對比與取捨

| | PBT（Ch 15） | 符號執行 CrossHair（Ch 24） | BMC：Kani / CBMC | 演繹驗證 Dafny（Ch 26） |
|---|---|---|---|---|
| 輸入怎麼來 | 隨機抽樣 | 符號，逐路徑 | 符號，所有路徑合成一條公式 | 符號，所有輸入 |
| 迴圈 | 照跑 | 照跑到深度上限 | 展開到界限 k，用 unwinding assertion 確認夠不夠 | 要人寫 loop invariant |
| SUCCESSFUL 的意思 | 抽到的都過 | 探索到的路徑都過 | 界限內所有輸入都過 | 所有輸入都過（相信 Z3 與規格） |
| 反例 | 有，會縮小 | 有 | 有，不縮小（concrete playback） | 只說證不出 |
| 自動檢查 | 只有 exception | 只有 exception | 溢位、越界、指標、除以零、panic | 陣列越界、除以零等 |
| 成本主因 | 執行次數 | 路徑數 | 公式大小（位元寬度 × 展開深度 × 分支） | 人寫不變量的時間 |
| 驗的是 | 真正的程式 | 真正的 Python | 真正的 Rust/C（本課是 port） | Dafny 程式（可編譯出去） |

**什麼時候不要用 BMC**：主要邏輯是大量 64 位元乘除（金融、密碼學）而且需要寬的輸入範圍；迴圈次數由資料決定且沒有合理上限（解析器、網路協定的主迴圈）；程式重度依賴並行（ICSE-SEIP 2022 §3.1.1 說當時的 Kani 專注循序程式、遇到並行結構會直接失敗；現況請查 Kani 文件的 Rust feature support 頁）。這些情況下 PBT/fuzz 先上，或者把要證的核心抽成小函式、用 Dafny 或 Verus 寫不變量。

## 在 tabsplit 上：抓到什麼、漏掉什麼

先講清楚對象：**Kani 與 CBMC 都沒有跑在 tabsplit 本身**。tabsplit 是 Python，我們驗的是 Rust port（`lab/ch25/rs/`）；C 的 `split.c` 是另寫的小例子，不對應任何 B 編號。port 和原版的差異：

| 項目 | Python 原版 | 本章的 Rust port | 影響 |
|---|---|---|---|
| 整數 | 任意精度 `int` | `i64` / `u32` | port 多了一個溢位 bug（Kani 抓到，**不在 B1–B12**）；修正版對超大金額回傳錯誤，原版不會 |
| 除法 | `//` 向負無窮 | allocate：`/` 向零（沿用 Ch 15 的 port） | B1 的症狀不同：`(-1,[1,1,1])` 原版得 `[1,-1,-1]`（不公平），port 得 `[-1,0,0]`（公平）。Ch 23 的 port 用 `div_euclid`，行為和原版一致；本課因此有兩份 B1 行為不同的 port |
| settle 的資料結構 | `dict`、`list`、`sorted` | 最多 4 人的陣列、索引代替名字、插入排序 | B5 的觸發條件保留；超過 4 人（規格上限 `MAX_PARTICIPANTS = 50`）、名字相關的行為完全沒驗 |

| 編號 | 結果 | 說明 |
|---|---|---|
| **B1** | **抓到**（在 port 上） | 只有寫了公平性斷言才抓到；`total` ±1,000,000、權重 0–3、3 人時約 21 秒。只靠自動檢查（`alloc_no_panic`）抓不到 |
| B1 變體 | **漏掉** | `allocate(1, [0,1,1])` 在 port 上得 `[1,0,0]`：權重 0 的人拿到零頭。公平性只比「同權重」，規格沒寫權重 0 不分錢，所以沒有斷言會失敗（和 Ch 23 結論相同）。修正版的 `w > 0` 條件順手避開了它，但那不是 Kani 證出來的 |
| **B5** | **抓到**（在 port 上，確定性） | 4 人、淨額 −3..3 時每次都給出反例（例如 `[3,1,-1,-3]`；原始碼改動前也給過其他組）；PBT 在 Ch 15 是 10/50 |
| 溢位 | **抓到**（port 專屬） | 不在 B1–B12；Python 原版沒有這個 bug |
| B2、B6、B7、B8 | 本章未嘗試 | 解析字串；需要把 Python 的 `Decimal`、字串處理也翻成 Rust，翻譯的工作量和誤差都比驗證本身大 |
| B3、B4 | 本章未嘗試 | float 換匯的位元級驗證 CBMC 做得到（`--float-overflow-check`），但需要另寫 port |
| B9–B12 | 不在射程內 | `eval`、import 方向、依賴、測試品質都不是「輸入 → 輸出」的性質 |

和 Ch 15 對照，最大的差別在 B5：PBT 是「有時抓到」，BMC 在界限內是「一定抓到」。但兩者的保證都打了折：PBT 驗的是真正的 Python、靠運氣；BMC 有保證，驗的卻是我們手寫、改過資料結構的 port。

## 踩雷集錦

1. **把 SUCCESSFUL 讀成「程式正確」**：它的完整意思是「在這個 harness 的假設、這個展開界限、這個整數寬度下，被檢查的性質對所有輸入成立」。本章 `fixed_sym_small` 證的是 3 人、±100；拿它去說「allocate 證過了」是誤導。報告 BMC 結果時，把 harness 的 `assume` 與 `unwind` 一起貼出來。
2. **以為 `--unwind` 給小一點只是比較不完整**：有 unwinding assertion 時，界限不夠會直接 FAILED（好事）；把它關掉（`--no-unwinding-assertions`、或在 Kani 用 `--no-unwinding-checks`），截斷的執行會默默消失，本章看到有 bug 的 C 程式因此「成功」。界限要從規格推算（最大人數 + 1），再讓 unwinding assertion 確認。
3. **`assume` 寫得太強**：矛盾的假設讓斷言不可達，結果永遠成功。每個 harness 放一個 `kani::cover!`（CBMC 可以臨時插一個 `assert(0)`）確認斷言真的被走到。agent 寫 harness 時尤其要審 `assume`。
4. **以為 CBMC 的「SUCCESS」都代表被檢查過**：`cbmc --function harness_heap` 會列出整個檔案的所有性質，包括另一個 harness 裡、根本不可達的斷言，它們也顯示 SUCCESS。本章 run.sh 第 10 節：從 `harness_heap` 跑，另一個 harness 的 `sum preserved` 顯示 SUCCESS，但它在 `harness_array` 裡明明是 FAILURE。只看你指定的入口走得到的那些，或插一個 `assert(0)` 確認可達。
5. **把 concrete playback 的反例當成最小反例**：BMC 沒有 shrinking，`-43691` 是 solver 碰巧找到的值。要短的反例，收窄 `assume` 再跑，或把它交給 PBT 縮。

## 進階：再往深一層

**從有界到無界：contracts。**BMC 的界限問題有標準解法：替迴圈寫 loop invariant、替函式寫 pre/post condition，工具就不必展開，改用歸納法證明。Kani 有實驗中的 `-Z function-contracts` 與 `-Z loop-contracts`（`cargo kani --help` 可看到；`autoharness` 子指令會自動開啟兩者）。2026 年的 Kani 論文（Delmas 等，arXiv 2607.01504，ASE 2026 Industry Showcase）描述了這條路：用 contracts、量詞、stubbing 從有界走到無界，並說 Kani 在 Rust 標準函式庫驗證計畫的 CI 裡每次變更驗證超過 16,000 個 harness（論文自述）。本章沒有實測 contracts。

**stubbing**（本章**未實測**）：`#[kani::stub(原函式, 替身)]`（要加 `-Z stubbing`）把昂貴的函式（例如本章的 64 位元除法所在的函式）換成一個只滿足規格的替身，先證替身的呼叫者，再另外證原函式符合規格。這是把一個巨大公式拆成幾個小公式的標準做法。

## 動手練習

1. 把 `alloc_b1_fair` 的 `total` 範圍改成 ±10，重跑 concrete playback，看反例是否變小；再改成 ±2，它還找得到嗎？用 Ch 15 的推理解釋為什麼找不到時代表什麼。
2. 在 `settle_b5` 前加 `kani::cover!(m >= 3, "three transfers")`，確認 4 人的界限下真的會出現 3 筆轉帳；再加一條「轉帳筆數 ≤ 非零淨額人數 − 1」（tabsplit 規格第 3 條）的斷言，跑修正版。
3. 在 `split.c` 的 `harness_heap` 裡把 `malloc` 的大小改成 `sizeof(int32_t) * (n - 1)`，預測 CBMC 會在哪一行報什麼，再跑一次確認。
4. 把 `fixed_sym_wide` 拆成四個 harness（每個固定一個 `w[0]` 值），各自計時；拆開之後總時間比一個大 harness 短還是長？

## 本章重點整理

- BMC 把程式展開到界限 k，所有路徑合成一條 `C ∧ ¬P` 的公式交給 SAT solver：SAT 是反例，UNSAT 是「界限內所有輸入都對」。源頭是 Biere 等 1999（SAT 取代 BDD）與 Clarke/Kroening/Lerda 2004（CBMC，展開 C 的迴圈）。
- unwinding assertion 確認界限夠大；沒有它，截斷的執行默默消失，SUCCESSFUL 可能完全空洞。CBMC 6.11 實測預設開啟（CHANGELOG：6.0.0 加入 `--no-unwinding-assertions`），Kani 從 2022 年的論文起就打開它。
- Kani = rustc 後端，MIR → goto-program → CBMC；溢位、越界、panic 自動檢查，在 tabsplit 的 Rust port 上抓到 port 專屬的溢位、B1、B5（後兩者要自己寫斷言）。
- 成本主要來自位元寬度、乘除電路與展開深度；同一個修正版，±100 約 25–40 秒證完、±1,000,000 兩分鐘內證不完。報告結果時要連同界限一起報。
- 三個「假成功」：關掉 unwinding assertions、關掉檢查旗標、矛盾的 `assume`。用 `kani::cover!` 或 `assert(0)` 確認斷言可達。

## 自我檢核

- [ ] 不看本章，畫出 `while` 迴圈展開 3 次的樣子，標出 unwinding assertion 在哪裡、它在問什麼。
- [ ] 有人說「Kani 證過了，這個函式沒有 bug」，你會追問哪三件事？
- [ ] 解釋為什麼 `split.c` 的有 bug 版本在 `--unwind 5` 時 unwinding assertion 失敗，而修正版 5 就夠。
- [ ] 用自己的話說明 Kani 的反例為什麼不是最小的，以及你會怎麼得到一個小的反例。
- [ ] 說出本章 Rust port 和 tabsplit 原版至少兩個差異，以及它們各自讓「Kani 抓到 B1」這句話打了什麼折扣。

## 延伸閱讀

### 論文

- **[Symbolic Model Checking without BDDs](https://fmv.jku.at/papers/BiereCimattiClarkeZhu-TACAS99.pdf)** — Armin Biere、Alessandro Cimatti、Edmund Clarke、Yunshan Zhu，TACAS 1999（LNCS 1579，[DOI](https://doi.org/10.1007/3-540-49059-0_14)）
  - **核心貢獻**：提出 bounded model checking：只找長度 ≤ k 的反例，把問題化成命題可滿足性，用 SAT solver 取代 BDD
  - **讀哪裡**：§2 Example（三個位元的移位暫存器，展開兩次的公式寫得很具體）；§5 Determining the bound（diameter：要展開多深才能涵蓋所有可達狀態，以及為什麼算出它本身就很難）。§3、§4 的 LTL 語意與翻譯可以先跳過
  - **前提知識**：命題邏輯、知道 SAT 是什麼；有限狀態機
- **[A Tool for Checking ANSI-C Programs](https://www.kroening.com/papers/tacas2004.pdf)** — Edmund Clarke、Daniel Kroening、Flavio Lerda，TACAS 2004（LNCS 2988，[DOI](https://doi.org/10.1007/978-3-540-24730-2_15)）
  - **核心貢獻**：CBMC 的原始論文，把 BMC 從硬體電路搬到 C 程式
  - **讀哪裡**：§2.1 Generating the Formula（五個步驟、unwinding assertion 的定義、SSA 範例），只有兩頁；§2.2 用未解釋函數處理動態大小陣列
  - **前提知識**：C、SSA 的基本概念（每個變數只賦值一次）
- **[Verifying Dynamic Trait Objects in Rust](https://cs.wellesley.edu/~avh/dyn-trait-icse-seip-2022-preprint.pdf)** — Alexa VanHattum、Daniel Schwartz-Narbonne、Nathan Chong、Adrian Sampson，ICSE-SEIP 2022
  - **核心貢獻**：Kani 的第一篇論文；描述 MIR → Goto-C 的架構，以及用 trait 資訊限制函式指標目標，讓 Firecracker 的 harness 變得可解
  - **讀哪裡**：§3.1（架構、預設檢查、為什麼打開 unwinding assertions、為什麼選 MIR）；§4.2 Firecracker 案例的時間數字。§3.2 vtable 細節可跳
  - **前提知識**：Rust 的 trait 與 `dyn`；本章「底層機制」一節
- **[Kani: A Model Checker for Rust](https://arxiv.org/abs/2607.01504)** — Rémi Delmas 等 12 位作者，ASE 2026 Industry Showcase（arXiv 2026-07）
  - **核心貢獻**：Kani 現況的總覽：預設性質、contracts 與 loop contracts、stubbing、產業案例、在標準函式庫驗證中的規模
  - **讀哪裡**：§3（架構與預設性質）、§4.1（展開與 completeness）、§4.4（loop contracts）；案例研究挑一個讀
  - **前提知識**：本章全部；Hoare 邏輯的 pre/post condition 概念有幫助（Ch 26 會教）

### 官方文件

- **[Kani — Loops, unwinding, and bounds](https://model-checking.github.io/kani/tutorial-loop-unwinding.html)**
  - **讀哪裡**：整頁；「界限 = 圈數 + 1」與 `default-unwind` 的設定建議
  - **學到什麼**：`#[kani::unwind]`、`--default-unwind`、unwinding assertion 失敗時的輸出長什麼樣。前提知識：本章第一個 harness
- **[Kani — Concrete Playback](https://model-checking.github.io/kani/reference/experimental/concrete-playback.html)**
  - **讀哪裡**：整頁，特別是 Limitations 一段（多個斷言失敗、非 panic 檢查、版本綁定）
  - **學到什麼**：`print` 與 `inplace` 的差別、`cargo kani playback` 的用法
- **[CBMC CHANGELOG](https://github.com/diffblue/cbmc/blob/develop/CHANGELOG)**
  - **讀哪裡**：「CBMC 6.0.0」的 Major Changes
  - **學到什麼**：預設檢查、unwinding assertions、`malloc` 可能回傳 NULL 這些預設值是哪一版改的；讀舊教學時用它判斷旗標是否還需要。前提知識：無

下一章離開「展開到界限」，改成由 agent 寫出 loop invariant 與 pre/post condition，讓 Dafny 對**所有**輸入證明，看看 vericoding 能把這條路推多遠。

→ [Ch 26 Dafny 與 vericoding：讓 agent 寫驗證過的程式](./26-dafny-vericoding.md)
