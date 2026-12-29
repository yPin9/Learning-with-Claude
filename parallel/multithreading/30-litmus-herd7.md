# Ch 30 — Litmus test 與 herd7

> **目標**：能把一段並行協定縮成 litmus test，用 herd7 在 x86-TSO、AArch64、C11 三種模型下窮舉結果，並正確解讀輸出。

> **環境**：herd7、litmus7、diyone7 皆為 7.59，在 [Ch 0](./00-environment-setup.md) 建立的 `mtlab` 容器（Ubuntu 24.04）內執行。litmus7 的實機測試跑在 AMD Ryzen 7 5700G 上。AArch64 與 C11 的結果是**模型推導**，不是在 ARM 硬體上量到的。

## 為什麼需要這個？

前面幾章留下一個難題。測試只能告訴你「看過什麼」，不能告訴你「不可能看到什麼」；x86 又看不到 ARM 的重排。人工列舉也不可靠，四個 thread 的 IRIW 就有幾十種組合。

研究者的做法是把問題縮到最小：幾行程式，加上一個「最後可能是這樣嗎？」的問題，稱為 **litmus test**（石蕊測試，沾一下就知道酸鹼）。早年廠商手冊用文字說明允許哪些結果，常有歧義。後來 Alglave、Maranget、Tautschnig 等人把模型寫成可執行的檔案，由 **herd7** 讀取並自動算出所有允許的結果。Arm 的官方記憶體模型也以這種 `cat` 格式提供。

[Ch 23](./23-model-checking.md) 的 model checking 窮舉的是**交錯**。herd7 窮舉的是**記憶體模型允許的執行**，因此連「不是任何交錯」的弱記憶體行為也涵蓋在內。

## 先建立直覺

herd7 像一位只看卷宗的法官。它不跑程式，而是列出所有「故事版本」，也就是每個讀取各讀到哪個寫入，再拿法條逐一檢查，違法的剔除，剩下的就是允許的結果。

```text
 litmus test ──► 列出所有候選執行 ──► 用模型（.cat）過濾 ──► 剩下的最終狀態
 （小程式）      （誰讀到誰的寫入）    （x86tso / aarch64      （再看你問的條件
                                        / C11 …）                有沒有出現）
```

因此它的 `Never` 是「在這個模型下，這支小程式不可能」的證明，不是沒碰到。限制也在這裡：結論只對**這支小程式**與**這份模型**有效。

## 第一個 litmus test：SB

把下面存成 `SB.litmus`：

```text
X86_64 SB
"store buffering"
{ x=0; y=0; }
 P0            | P1            ;
 movl $1,(x)   | movl $1,(y)   ;
 movl (y),%eax | movl (x),%eax ;
exists (0:rax=0 /\ 1:rax=0)
```

| 部分 | 意義 |
|---|---|
| `X86_64 SB` | 架構與測試名稱；架構決定預設模型 |
| `"store buffering"` | 說明文字，可省略 |
| `{ x=0; y=0; }` | 初始狀態 |
| `P0 \| P1 ;` | 每欄一個 thread，用 `\|` 分隔，每列以 `;` 結尾 |
| `exists (...)` | 要問的最終狀態；`0:rax` 是 P0 的暫存器，`/\` 是「且」 |

執行：

```bash
docker run --rm -v "$PWD":/work -w /work mtlab herd7 SB.litmus
```

```text
Test SB Allowed
States 4
0:rax=0; 1:rax=0;
0:rax=0; 1:rax=1;
0:rax=1; 1:rax=0;
0:rax=1; 1:rax=1;
Ok
Witnesses
Positive: 1 Negative: 3
Condition exists (0:rax=0 /\ 1:rax=0)
Observation SB Sometimes 1 3
Time SB 0.01
Hash=7607b7a9e1933bfaa01eba39d6acfebe
```

### 逐行解讀

- **`Test SB Allowed`**：這行只表示你的問題形式是 `exists`，也就是「允許嗎」。它**不是答案**。就算結果是不可能，這行照樣印 `Allowed`。
- **`States 4`** 與之後各行：模型允許的所有最終狀態。
- **`Ok` / `No`**：`exists` 的條件是否至少成立一次。
- **`Positive: 1 Negative: 3`**：允許的執行中，符合與不符合條件的數量。這是執行的種類數，**不是機率**。
- **`Observation SB Sometimes 1 3`**：看這行就對了。

| Observation | 意思 |
|---|---|
| `Never` | 沒有任何允許的執行符合條件，模型禁止 |
| `Sometimes` | 有些符合、有些不符合，模型允許 |
| `Always` | 所有允許的執行都符合 |

## 底層機制：它是怎麼運作的？

### 事件與關係

herd7 把每次記憶體存取變成一個**事件**，再用幾種關係連起來：

| 關係 | 全名 | 意義 |
|---|---|---|
| `po` | program order | 同一 thread 的程式順序 |
| `rf` | reads-from | 某個寫入 → 讀到它的讀取 |
| `co` | coherence order | 同一位址所有寫入的順序 |
| `fr` | from-reads | 讀取 → **比它讀到的值更新**的寫入 |

`fr` 最不直覺：我讀到舊值，代表那個新的寫入「在我之後」才生效。它可以由 `rf` 與 `co` 推出。名稱後面加 `e`（例如 `rfe`）表示跨 thread（external）。

SB 的 `0, 0` 畫成圖就是一個環：

```text
        P0                        P1
   a: W x=1                  c: W y=1
      │ po                      │ po
      ▼                         ▼
   b: R y=0                  d: R x=0

   b ─fr→ c   （b 讀到舊的 y，所以 c 在它之後）
   d ─fr→ a   （d 讀到舊的 x，所以 a 在它之後）

  環：a ─po→ b ─fr→ c ─po→ d ─fr→ a
```

### 模型就是「哪些環違法」

在 sequential consistency 下，`po`、`rf`、`co`、`fr` 合起來不准有環，因為所有事件要能排成一直線。上面有環，所以 SC 禁止。可以指定模型驗證：

```bash
docker run --rm -v "$PWD":/work -w /work mtlab herd7 -model sc.cat SB.litmus
```

輸出的關鍵行變成 `Observation SB Never 0 3`。

x86-TSO 則把「寫 → 讀」的 `po` 從檢查中移除。容器裡的 `x86tso.cat` 核心只有幾行：

```text
let po_ghb = WW(po) | RM(po)
...
let ghb = mfence | implied | po_ghb | rfe | fr | co
acyclic ghb as tso
```

- `WW(po)`：寫到寫的程式順序保留。
- `RM(po)`：讀到任何存取的程式順序保留（M 指讀或寫）。
- **缺少的就是 `WR(po)`**：寫到讀。除非中間有 `mfence` 或 `lock` 類指令（`implied`）。
- `acyclic ghb`：保留下來的關係不准有環。

[Ch 25](./25-store-buffer-reordering.md) 的 store buffer 機器與這幾行是同一件事的兩種描述。SB 的環需要兩條 `WR(po)`，它們不在 `ghb` 裡，所以環不成立，結果被允許。

> 上面摘自容器內的 `/root/.opam/default/share/herdtools7/herd/x86tso.cat`。herd7 對 x86 測試實際載入的預設檔可能是同系列的 `x86tso-mixed.cat`（我們輸出的圖標示為「x86 TSO Mixed」），對這些基本測試的概念相同。

## 四個經典測試

| 名稱 | 程式 | 問題 | 測的是 |
|---|---|---|---|
| **SB** | 各自寫己方、讀對方 | 都讀到 0？ | 寫→讀 |
| **MP** | 寫資料、寫旗標／讀旗標、讀資料 | 見旗標不見資料？ | 寫→寫與讀→讀 |
| **LB** | 各自讀一個、再寫另一個 | 都讀到對方的 1？ | 讀→寫 |
| **IRIW** | 兩個寫者、兩個反向讀者 | 讀者看法相反？ | 寫入傳播 |

### x86-TSO

| 測試 | Observation | 解讀 |
|---|---|---|
| SB | `Sometimes 1 3` | 唯一放鬆的重排 |
| SB，兩邊 `mfence` | `Never 0 3` | 修好了 |
| SB，只有一邊 `mfence` | `Sometimes 1 3` | 必須兩邊都有 |
| MP | `Never 0 3` | 普通 `mov` 就安全 |
| LB | `Never 0 3` | 讀不會被後面的寫超車 |
| IRIW | `Never 0 15` | 大家對寫入順序看法一致 |

### AArch64

AArch64 的 litmus 要先把位址放進暫存器：

```text
AArch64 MP
"plain"
{
0:X1=x; 0:X3=y;
1:X1=x; 1:X3=y;
}
 P0          | P1          ;
 MOV W0,#1   | LDR W0,[X3] ;
 STR W0,[X1] | LDR W2,[X1] ;
 STR W0,[X3] |             ;
exists (1:X0=1 /\ 1:X2=0)
```

```text
Test MP Allowed
States 4
1:X0=0; 1:X2=0;
1:X0=0; 1:X2=1;
1:X0=1; 1:X2=0;
1:X0=1; 1:X2=1;
Ok
Witnesses
Positive: 1 Negative: 3
Condition exists (1:X0=1 /\ 1:X2=0)
Observation MP Sometimes 1 3
```

（省略 Time 與 Hash。）第三個狀態就是「看到旗標，資料卻是舊的」。其他變體：

| 測試 | Observation |
|---|---|
| MP，兩邊 `DMB ISH` | `Never 0 3` |
| MP，只有寫者 `DMB ISH` | `Sometimes 1 3` |
| MP，`DMB ISHST` 配 `DMB ISHLD` | `Never 0 3` |
| MP，`STLR` 配 `LDAR` | `Never 0 3` |
| MP，`STLR` 配 `LDAPR` | `Never 0 3` |
| SB | `Sometimes 1 3` |
| SB，`STLR` 配 `LDAR` | `Never 0 3` |
| LB | `Sometimes 1 3` |
| LB，兩邊有資料相依 | `Never 0 3` |
| IRIW | `Sometimes 1 15` |
| IRIW，讀者用 `LDAR` | `Never 0 15` |

四個基本測試在 ARM 上**全部允許**。這就是「弱記憶體模型」的具體樣子。

### C11

C 的 litmus 語法接近 C，每個 `Pn` 是一個 thread，參數是共享變數的指標，未寫初值就是 0：

```c
C MP+relacq

{ }

P0 (atomic_int* x, atomic_int* y) {
  atomic_store_explicit(x, 1, memory_order_relaxed);
  atomic_store_explicit(y, 1, memory_order_release);
}

P1 (atomic_int* x, atomic_int* y) {
  int r0 = atomic_load_explicit(y, memory_order_acquire);
  int r1 = atomic_load_explicit(x, memory_order_relaxed);
}

exists (1:r0=1 /\ 1:r1=0)
```

| 測試 | relaxed | release/acquire | seq_cst |
|---|---|---|---|
| SB | `Sometimes 1 3` | `Sometimes 1 3` | `Never 0 3` |
| MP | `Sometimes 1 3` | `Never 0 3` | （未列，較強故同樣禁止） |
| LB | `Sometimes 1 3` | `Never 0 3` | （同上） |
| IRIW | （未測） | `Sometimes 1 15` | `Never 0 15` |

拿三種模型對照同一個 MP：

```text
              x86-TSO        AArch64          C11
MP 全普通     Never          Sometimes        relaxed：Sometimes
MP 有序       （不需要）     stlr/ldar：Never release/acquire：Never
```

**寫 C 就要看 C11 那一欄。** x86 說 `Never` 只代表那段機器碼在 x86 上安全；你的 C 程式還要經過編譯器，也可能換平台。

## 進一步用法：偵測 data race

C 模型還會回報 data race。把資料改成普通 `int`，旗標用 relaxed：

```c
C MP+na_rlx

{ }

P0 (int* x, atomic_int* y) {
  *x = 1;
  atomic_store_explicit(y, 1, memory_order_relaxed);
}

P1 (int* x, atomic_int* y) {
  int r0 = atomic_load_explicit(y, memory_order_relaxed);
  int r1 = 0;
  if (r0 == 1) { r1 = *x; }
}

exists (1:r0=1 /\ 1:r1=0)
```

```text
Test MP+na_rlx Allowed
States 2
1:r0=0; 1:r1=0;
1:r0=1; 1:r1=0;
Undef
Witnesses
Positive: 1 Negative: 1
Flag *undef*
Condition exists (1:r0=1 /\ 1:r1=0)
Observation MP+na_rlx Sometimes 1 1
```

看到 **`Undef`** 與 **`Flag *undef*`** 就停下來：程式有 data race，行為未定義，上面列出的狀態不再有意義。把旗標換成 release/acquire 之後，旗標消失，結果是 `Never 0 2`。

> 讀 C 測試的順序：**先找 `Undef`，再看 `Observation`**。

### 模型本身也有版本

LB 全 relaxed，用不同的 C 模型會得到不同答案：

| 模型 | LB relaxed | 立場 |
|---|---|---|
| 預設（結果與 `c11_partialSC.cat` 相同） | `Sometimes 1 3` | 貼近標準，允許 |
| `rc11.cat` | `Never 0 3` | 禁止 `sb` 與 `rf` 形成環，以排除 out-of-thin-air |

用 `-model rc11.cat` 切換。兩者都沒有錯，是不同的設計選擇，背景見 [Ch 28](./28-memory-orders.md)。引用 herd7 結果時要連模型名稱一起寫。

## 在真的硬體上跑：litmus7

同一個檔案可以交給 **litmus7**。它產生 C 程式，在目前的機器上實際執行並統計：

```bash
docker run --rm -v "$PWD":/work -w /tmp mtlab litmus7 -s 100000 -r 10 /work/SB.litmus
```

`-s` 是每批的次數、`-r` 是批數，合計一百萬次結果。節錄：

```text
Test SB Allowed
Histogram (4 states)
486   *>0:rax=0; 1:rax=0;
499848:>0:rax=1; 1:rax=0;
499643:>0:rax=0; 1:rax=1;
23    :>0:rax=1; 1:rax=1;
Ok
Witnesses
Positive: 486, Negative: 999514
Condition exists (0:rax=0 /\ 1:rax=0) is validated
Observation SB Sometimes 486 999514
```

這裡的數字才是**次數**，你的會不同。同樣條件下，雙 `mfence` 的 SB 是 `Never 0 1000000`，MP 是 `Never 0 1000000`。

| | herd7 | litmus7 |
|---|---|---|
| 做什麼 | 依模型窮舉 | 在真機上反覆執行 |
| `Never` 的意義 | 模型禁止 | 這次沒看到 |
| `Sometimes` 的意義 | 模型允許 | 硬體真的會 |
| 需要目標硬體 | 不用 | 要 |

兩者互相檢驗。真機看到模型說 `Never` 的結果，代表模型或硬體有錯；模型說 `Sometimes` 而真機沒看到則很正常，架構保留了空間，這顆晶片不一定使用。

## 真實情境：把程式縮成 litmus test

假設你在審查這段 lock-free 程式：

```c
/* 發布者 */                              /* 讀者 */
buf[i] = item;                            if (tail > head)
stats++;                                      use(buf[head]);
tail = i + 1;
```

縮減步驟：

```text
1. 找出一條你擔心的壞結果：「看到新 tail，卻讀到舊 buf」
2. 只留相關變數：buf[i] → x，tail → y；stats 與問題無關，刪掉
3. 每個 thread 只留相關存取，保持原本順序
4. 值簡化成 0（舊）與 1（新）
5. 把壞結果寫進 exists
```

結果就是 MP。接著查表：relaxed 會壞，release/acquire 可以。這種「認出形狀」的能力比背規則有用：發布資料是 MP；互相舉手是 SB；兩個觀察者對事件順序的共識是 IRIW。

不想手寫時，可以用關係的環產生測試：

```bash
diyone7 -arch AArch64 -name MP+dmb.sy+addr DMB.SYdWW Rfe DpAddrdR Fre
```

它依序描述環上的邊：寫者用 `DMB SY` 隔開兩個不同位址的寫（`dWW`）、跨 thread 讀到（`Rfe`）、位址相依的讀（`DpAddrdR`）、讀到舊值（`Fre`）。輸出檔的本體是：

```text
 P0          | P1                  ;
 MOV W0,#1   | LDR W0,[X3]         ;
 STR W0,[X1] | EOR W2,W0,W0        ;
 DMB SY      | LDR W4,[X1,W2,SXTW] ;
 MOV W2,#1   |                     ;
 STR W2,[X3] |                     ;

exists (1:X0=1 /\ 1:X4=0)
```

`EOR W2,W0,W0` 的結果永遠是 0，但架構仍視為相依，所以是製造位址相依的慣用手法。

## 對比與取捨

| 工具 | 規模 | 弱記憶體 | 回答的問題 |
|---|---|---|---|
| herd7 | 十行以內 | 完整 | 這個小協定，模型允許嗎？ |
| litmus7 | 十行以內 | 看硬體 | 這顆 CPU 真的會嗎？ |
| 交錯式 model checker（Ch 23） | 演算法 | 看工具，多為 SC | 所有交錯都滿足不變量嗎？ |
| TSan（[Ch 19](./19-thread-sanitizer.md)） | 整支程式 | 以 happens-before 判斷 | 這次執行有 data race 嗎？ |
| 壓力測試 | 整支程式 | 看硬體 | 現在就會壞嗎？ |

建議組合：核心協定用 herd7，整支程式用 TSan 與壓力測試。

## 踩雷集錦

1. **把 `Test X Allowed` 當成答案**：它只反映 `exists` 這種問法。答案看 `Observation`。
2. **把 `Sometimes 1 3` 讀成 25% 機率**：那是執行種類的數量。litmus7 的數字才是次數。
3. **忽略 `Undef`**：C 測試有 data race 時，其他輸出都不能用。
4. **用 x86 測試證明 C 程式正確**：編譯器與其他平台都不在裡面。C 程式要用 C 模型。
5. **`exists` 寫錯，得到假的 `Never`**：例如把 `1:rbx` 打成別的暫存器。養成習慣：先寫一個**已知會壞**的弱版本，確認得到 `Sometimes`，再加強。
6. **縮減時刪掉了關鍵存取**：`Never` 只保證縮減後的版本。縮減過程要寫下理由。

## 進階：再往深一層

**畫出執行圖。** herd7 可以輸出 Graphviz 格式：

```bash
docker run --rm -v "$PWD":/work -w /work mtlab herd7 -show prop -o /work SB.litmus
```

`-show prop` 只畫符合條件的執行，會產生 `SB.dot`，裡面就有本章的事件與 `po`、`rf`、`fr`、`co` 邊。容器沒有安裝 `dot`，可以把檔案拿到裝有 Graphviz 的機器轉成圖片。

**工具也跟不上標準的每一次修訂。** [Ch 28](./28-memory-orders.md) 提過，release sequence 是否包含同 thread 的後續普通 store，C 與 C++20 答案不同；herd7 7.59 的 C 模型對這個測試回答 `Never`，屬於舊規則。遇到邊角情況，要打開 `.cat` 檔確認它寫了什麼。

**Linux kernel 有自己的模型。** 原始碼的 `tools/memory-model/` 內附 `linux-kernel.cat` 與大量 litmus test，用 herd7 執行 `smp_mb()`、`READ_ONCE()`、RCU 等操作。

## 動手練習

1. 建立本章的 `SB.litmus`，加上 `mfence`（記得兩欄對齊並各加一列），確認得到 `Never`。再刪掉其中一邊。
2. 寫出 C11 版的 SB，四個操作全用 `seq_cst`，然後一次只降級一個成 release 或 acquire。哪些降級會讓 `0, 0` 出現？先預測再跑。
3. 驗證 coherence：一個 thread 對 `x` 寫 1，另一個連讀 `x` 兩次，全用 relaxed，問「先讀到 1、再讀到 0」。對應 [Ch 27](./27-memory-model.md) 的哪條規則？
4. 把 [Ch 29](./29-fences-x86-arm.md) 的「release store 後面再接一個 relaxed store」寫成 C 測試，問讀者看到第三個寫入時是否必定看到第一個。

練習 2 的參考：四種單一降級都變成 `Sometimes 1 3`，一個都不能少。練習 3 的參考（我們的輸出）：`Observation CoRR Never 0 3`，對應 read-read coherence。練習 4：release store 版是 `Sometimes 1 3`，換成 release fence 則是 `Never 0 3`。

## 本章重點整理

- Litmus test 是「極小程式加一個最終狀態的問題」；herd7 依模型窮舉所有允許的執行。
- 模型的本質是規定 `po`、`rf`、`co`、`fr` 的哪些組合不准成環。
- 看 `Observation` 那行；C 測試要先看有沒有 `Undef`。
- 發布資料是 MP，互相舉手是 SB；認出形狀就知道需要哪種 order。

## 自我檢核

- [ ] 不看筆記，能否畫出 MP 壞結果的環，並標出每條邊的關係名稱？
- [ ] 能否說明 herd7 與 litmus7 的 `Never` 有什麼不同？
- [ ] 如果面試官給你一段旗標協定，你能否在幾分鐘內指出它是 SB 還是 MP？
- [ ] 為什麼同一支程式在 `rc11.cat` 與預設模型下答案不同，卻都不算錯？

## 延伸閱讀

### 論文

- **[Herding Cats: Modelling, Simulation, Testing, and Data-mining for Weak Memory](https://arxiv.org/abs/1308.6810)** — Alglave、Maranget、Tautschnig，ACM TOPLAS（2014）
  - **核心貢獻**：提出 herd 的框架，用少數公理描述 SC、TSO、Power、ARM。
  - **讀哪裡**：引言與介紹 litmus test、執行圖的前幾節；證明與資料探勘部分可跳過。
  - **注意**：當中的 ARM 模型早於 ARMv8，現行版本以容器內的 `aarch64.cat` 為準。

### 文章

- **[Memory Consistency Models: A Tutorial](https://jamesbornholt.com/blog/memory-models/)** — James Bornholt
  - **能學到什麼**：從交錯到 SC 再到 TSO 的入門圖解；覺得本章的環太抽象時先讀這篇。
- **[Hardware Memory Models](https://research.swtch.com/hwmm)** — Russ Cox（2021）
  - **讀哪裡**：ARM/POWER 一節，以及各 litmus test 在不同硬體上的對照。

### 官方文件

- **[Simulating memory models with herd7](https://diy.inria.fr/doc/herd.html)**
  - **讀哪裡**：前段的執行範例與命令列選項；`cat` 語言的部分在你想改模型時再看。
  - **關聯**：本章 `-model`、`-show`、`-o` 選項的完整說明。

到這裡，你有了判斷順序對錯的工具。下一個 Part 用它們做出第一把自己的鎖。

→ [Ch 31 Spinlock](./31-spinlock.md)
