# Ch 34 — Miscompile 解剖與最小化

> **目標**：遇到「開了 -O2 就壞掉」時，能分辨是自己的 UB 還是編譯器的錯；確定是編譯器的錯之後，能找出是哪個 pass，並縮成十行以內的重現範例。

> **環境**：LLVM/clang 23.1.8、gcc 11.4，WSL2 Ubuntu 22.04，x86-64。本章的 bug 在 23.1.8 上能重現，但已經在 LLVM 主線修好；更新的版本可能看不到同樣的結果。

## 為什麼需要這個？

下面這支小程式沒有未定義行為，結果卻隨最佳化等級改變：

```c
#include <stdio.h>

typedef unsigned _BitInt(24) u24;

/* x 最低的 1 從最高位數過來是第幾位，再和 23 做 XOR。x 不可為 0。 */
__attribute__((noinline)) unsigned low_xor(u24 x) {
    u24 low = x & -x;                    /* 只留最低的 1 */
    unsigned lz = __builtin_clzg(low);   /* 24 位元的 leading zeros */
    return lz ^ 23;
}

int main(void) {
    printf("%u\n", low_xor((u24)0x4000));
}
```

```
$ clang -O0 ctlz.c -o ctlz && ./ctlz
30
$ clang -O2 ctlz.c -o ctlz && ./ctlz
14
```

手算一次。`0x4000` 是第 14 個位元（從 0 數），24 位元寬時前面有 23 - 14 = 9 個零。`9 ^ 23` 是 `01001 ^ 10111 = 11110`，也就是 30。`-O2` 的 14 是錯的。

編譯器把正確的程式翻譯成錯誤的機器碼，叫做 **miscompile**（錯誤編譯，也稱 wrong-code bug）。它比編譯器當掉更麻煩，因為沒有任何訊息告訴你出事了。

不過在你懷疑編譯器之前，先看另一個事實：多數「-O2 才壞」的程式，錯在程式自己。早年大家靠逐行註解掉程式、比對兩份組語來找原因，專案一大就行不通。現在有一套固定流程，每一步都能自動化。這一章就走完一次。

## 先建立直覺：兩份供詞

把 `-O0` 和 `-O2` 想成兩個證人，看同一段原始碼後說出結果。

```
                   原始碼
                 /        \
            -O0 說 30    -O2 說 14
                 \        /
                供詞不一致
                     |
        原始碼本身有沒有「怎麼說都對」的空間？
              /                    \
           有（UB）               沒有
        兩份供詞都合法         至少一個在說謊
        去修自己的程式         找出是哪個 pass
```

關鍵是中間那個問題。如果程式有 UB，C 標準沒有規定答案，兩個證人都不算錯。要先排除這條路，後面的調查才有意義。

這個比喻的限制：兩份供詞一致也不代表都對，它們可能一起錯。後端和前端的 bug 在 `-O0` 也會出現。

> 如果你對 UB 和 poison 還不熟，先回看 [Ch 8 — UB、poison 與 freeze](./08-ub-poison-freeze.md)。

## 第一步：先懷疑自己

拿一個反面教材。這支程式也是 `-O0` 和 `-O2` 不同，但三個差異全是作者的錯：

```c
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>

__attribute__((noinline)) int will_wrap(int x) {
    return x + 1 < x;                 /* 想檢查溢位，但有號溢位是 UB */
}

__attribute__((noinline)) int first_positive(const int *a, int n) {
    int found;                        /* 忘了給初值 */
    for (int i = 0; i < n; i++)
        if (a[i] > 0) { found = i; break; }
    return found == n;                /* 全部非正時讀到未初始化的值 */
}

__attribute__((noinline)) int alias(int *i, float *f) {
    *i = 1;
    *f = 2.0f;                        /* i 與 f 其實指到同一塊 */
    return *i;
}

int main(void) {
    int neg[3] = {-1, -2, -3}, cell;
    printf("wrap=%d uninit=%d alias=%#x\n", will_wrap(INT_MAX),
           first_positive(neg, 3), alias(&cell, (float *)&cell));
}
```

```
$ clang -O0 ub.c -o ub && ./ub
wrap=1 uninit=0 alias=0x40000000
$ clang -O2 ub.c -o ub && ./ub
wrap=0 uninit=1 alias=0x1
```

`0x40000000` 是浮點數 `2.0f` 的位元樣式。最佳化器假設 `int *` 和 `float *` 不會指到同一塊（strict aliasing，見 [Ch 7](./07-alias-analysis.md)），所以直接回傳剛寫入的 1。

### 三種 UB，三種 sanitizer

Sanitizer 是編譯器插入的執行期檢查。沒有一個能抓到全部：

```
$ clang -w -O0 -g -fsanitize=undefined ub.c -o ub && ./ub
ub.c:6:14: runtime error: signed integer overflow: 2147483647 + 1 cannot be represented in type 'int'
...
$ clang -w -O0 -g -fsanitize=memory ub.c -o ub && ./ub
==952511==WARNING: MemorySanitizer: use-of-uninitialized-value
    #0 0x555555620d1e in first_positive ub.c:13:5
...
$ clang -w -O1 -g -fsanitize=type ub.c -o ub && ./ub
==948067==ERROR: TypeSanitizer: type-aliasing-violation on address 0x7ffd71c62ee4 ...
WRITE of size 4 at 0x7ffd71c62ee4 with type float accesses an existing object of type int
...
```

每個工具各抓到一個，也各漏掉兩個。所以要全部跑過。

還有一個容易踩的坑。把 MemorySanitizer 改用 `-O1` 編譯：

```
$ clang -w -O1 -g -fsanitize=memory ub.c -o ub && ./ub
wrap=0 uninit=1 alias=0x1
```

警告消失了。最佳化器看到「讀未初始化的值」後，先把那次讀取摺疊掉，等到插入檢查時已經沒有東西可查。**抓 UB 時先用 `-O0` 跑一次**，不要只依賴平常的最佳化等級。

### 用旗標反證

另一個做法是取消編譯器的假設，看差異會不會消失：

```
$ clang -w -O2 -fwrapv -fno-strict-aliasing ub.c -o ub && ./ub
wrap=1 uninit=1 alias=0x40000000
```

`-fwrapv` 規定有號溢位要繞回，`-fno-strict-aliasing` 取消型別別名假設。加上後，`wrap` 和 `alias` 回到 `-O0` 的結果，這是「自己有 UB」的強烈線索。`uninit` 沒有對應的旗標，仍然不同。

這是線索，不是證明。關掉假設也會改變後面 pass 看到的 IR，有可能只是讓真正的 bug 躲起來。

### 用會追蹤 UB 的直譯器定案

Sanitizer 只涵蓋它認得的種類。LLVM 23 附的 `llubi` 直接解釋 IR，照 LangRef 追蹤 poison 與 undef，遇到 UB 就停。它回答的問題更精確：「這份還沒最佳化的 IR，語意上到底該輸出什麼？」

接下來換一個比較像真實程式的例子。`digest` 對一串 24 位元點陣圖算雜湊，問題函式藏在裡面：

```c
#include <stdio.h>
#include <stdint.h>

typedef unsigned _BitInt(24) u24;

static uint32_t rotl(uint32_t v, int k) { return v << k | v >> (32 - k); }

static uint32_t mix(uint32_t h, uint32_t v) {
    h ^= v * 0xcc9e2d51u;             /* murmur3 的常數，這裡只當亂數攪拌 */
    return rotl(h, 13) * 5 + 0xe6546b64u;
}

/* 用 24 格的位圖管理槽位，回傳最低可用槽的標籤 */
static unsigned tag(u24 free_map) {
    u24 low = free_map & -free_map;
    return __builtin_clzg(low) ^ 23;
}

__attribute__((noinline)) uint32_t digest(const uint32_t *maps, int n) {
    uint32_t h = 0;
    for (int i = 0; i < n; i++) {
        u24 m = (u24)maps[i];
        if (m == 0)
            continue;
        h = mix(h, tag(m));
        h = mix(h, (uint32_t)__builtin_popcountg(m));
    }
    return h;
}

int main(void) {
    uint32_t maps[] = {0x800000, 0x4000, 0xffffff, 0, 0x30, 0x700100};
    printf("%08x\n", digest(maps, 6));
}
```

`0xcc9e2d51` 與 `0xe6546b64` 取自 MurmurHash3，這裡只拿來攪亂數值，換成別的奇數也可以。

```
$ clang -O0 big.c -o big && ./big
63dbe71d
$ clang -O2 big.c -o big && ./big
618aa603
```

`undefined`、`address`、`memory`、`type` 四種 sanitizer 在 `-O1` 都沒有報告。接著請 `llubi` 判決：

```
$ clang -O2 -Xclang -disable-llvm-passes -S -emit-llvm big.c -o big.ll
$ llubi big.ll
63dbe71d
$ opt -O2 -S big.ll -o bigopt.ll && llubi bigopt.ll
618aa603
```

`-disable-llvm-passes` 讓 clang 產生「準備要用 -O2 最佳化、但還沒動手」的 IR。不能用 `-O0 -emit-llvm` 代替，因為 `-O0` 會替每個函式加上 `optnone` 屬性，之後 `opt` 會跳過它們。

兩份 IR 都沒有 UB，輸出卻不同。同一份輸入、同一套語意、兩個答案，問題落在 `opt -O2` 之中。這時才能說「編譯器錯了」。

## 第二步：是哪個 pass？

### 底層機制：opt-bisect-limit

LLVM 的 pass manager 在執行每個 pass 之前，會先問一個叫 `OptBisect` 的物件：「這個可以跑嗎？」它維護一個計數器，每問一次加一。編號超過上限就回答不行。

```
計數器     1      2      3    ...    36     37     38    ...   438
          pass   pass   pass        pass   pass   pass         pass
limit=37  [================ 執行 =================][=== 跳過 ===]
輸出       好 ........................ 好     壞     壞 ...... 壞
                                           ^
                                      第一個讓輸出變壞的編號
```

少跑幾個最佳化 pass，程式只會變慢，不該變錯。所以任何 limit 都應該得到正確輸出。「好」與「壞」的交界就是嫌犯，用二分搜尋找。

有些 pass 不能跳過，例如把 IR 變成機器碼的指令選擇。它們不參與編號，會一直執行。

```bash
#!/bin/bash
# 找出第一個讓輸出變壞的 pass 編號
good=$(./big0)
bad_at() {                                 # 只允許前 N 個可跳過的 pass
    clang -O2 -mllvm -opt-bisect-limit=$1 big.c -o bis 2> bis.log
    [ "$(./bis)" != "$good" ]
}
lo=0                                       # 已知好
hi=$(clang -O2 -mllvm -opt-bisect-limit=-1 big.c -o bis 2>&1 | grep -c '^BISECT')
bad_at $lo && { echo "limit=0 就壞了，不是可跳過的 pass 造成"; exit 1; }
bad_at $hi || { echo "全開也沒壞"; exit 1; }
while [ $((hi - lo)) -gt 1 ]; do
    mid=$(((lo + hi) / 2))
    if bad_at $mid; then hi=$mid; else lo=$mid; fi
    echo "limit=$mid -> $([ $hi = $mid ] && echo 壞 || echo 好)"
done
bad_at $hi
grep "($hi)" bis.log
```

```
$ clang -O0 big.c -o big0; bash bisect.sh
limit=219 -> 壞
limit=109 -> 壞
limit=54 -> 壞
limit=27 -> 好
limit=40 -> 壞
limit=33 -> 好
limit=36 -> 好
limit=38 -> 壞
limit=37 -> 壞
BISECT: running pass (37) instcombine on tag
```

438 個候選，9 次編譯就定位到「對函式 `tag` 執行的 InstCombine」。InstCombine 是 LLVM 的 peephole 最佳化器，負責把幾條指令改寫成更好的幾條。

腳本開頭先檢查 `limit=0`。如果全部跳過仍然壞掉，錯在不可跳過的部分，例如前端或指令選擇，二分搜尋就沒有意義。

### 二分搜尋的前提

二分搜尋假設「一旦壞了就一直壞」。實際上，後面的 pass 可能剛好把錯誤蓋掉，形成好、壞、好、壞的序列。腳本仍然會停在**某個**好壞交界，那個交界依然是有效證據，但不一定是唯一的。

另外要記住，被定位到的 pass 是**讓錯誤顯現**的 pass，不一定是**犯錯**的 pass。例如 A pass 在指令上留下一個不成立的 `nsw`，輸出還是對的；到了 B pass 合法地利用這個 `nsw`，結果才變壞。嫌犯是 B，真兇是 A。後面的 [Ch 36](./36-translation-validation.md) 會用逐 pass 驗證解決這個問題。

### 再往下：是 pass 裡的哪一次改寫？

InstCombine 裡有大量規則。LLVM 的 **debug counter** 可以限制它只處理前 N 條指令。用下一節縮小後的 `reduced.ll` 示範：

```
$ opt -passes=instcombine -debug-counter=instcombine-visit=0-6 reduced.ll -o - | llubi -
0000001e
$ opt -passes=instcombine -debug-counter=instcombine-visit=0-7 reduced.ll -o - | llubi -
0000000e
```

第 7 次造訪（從 0 數）的那條指令觸發了錯誤改寫。`0x1e` 是 30，`0x0e` 是 14，和開頭的小程式一樣。

## 第三步：縮小

`big.ll` 有 216 行。維護者需要的是能一眼看懂的範例。

**Delta debugging** 的想法很直接：刪掉一塊，問「還會壞嗎？」會就保留刪除，不會就還原，直到刪不動。C 原始碼有 C-Reduce 做這件事，LLVM IR 用 `llvm-reduce`。工具負責刪，你負責寫**判定腳本（interestingness test）**：回傳 0 代表「問題還在」。

### 先看一個寫壞的判定腳本

直覺的寫法是「最佳化前後的輸出不同，就算重現」：

```bash
#!/bin/bash
src=$(timeout 5 llubi "$1" 2>/dev/null) || exit 1
tgt=$(timeout 5 opt -passes=instcombine "$1" -o - 2>/dev/null |
      timeout 5 llubi - 2>/dev/null) || exit 1
[ -n "$src" ] && [ "$src" != "$tgt" ]
```

`llubi` 失敗就排除，看起來已經擋掉 UB。結果 `llvm-reduce` 交出這個：

```llvm
define i32 @main() {
  %1 = alloca i32, align 4
  %2 = load i32, ptr %1, align 4
  %3 = call i32 (ptr, ...) @printf(ptr @.str, i32 %2)
  ret i32 0
}
```

`tag` 不見了。它印出一塊沒有初始化的記憶體。讀到的是 `undef`，每次可以是不同的值，`llubi` 預設就用亂數代替，前後兩次自然不同。這是合法行為，和我們的 bug 無關。

縮小工具滑到另一個問題上，叫做 **bug slippage**。它不知道你在找什麼，只知道你的腳本說 0。

### 補上條件

讓 `llubi` 換一種 undef 取值再跑一次。如果輸出跟著變，代表程式讀了未初始化的值，拒絕：

```bash
#!/bin/bash
# 回傳 0 表示「這份 IR 仍然重現問題」
ulimit -v 4000000                           # KB；擋住失控的候選
f=$1
src=$(timeout 5 llubi "$f" 2>/dev/null) || exit 1          # 來源必須沒有 UB
tgt=$(timeout 5 opt -passes=instcombine "$f" -o - 2>/dev/null |
      timeout 5 llubi - 2>/dev/null) || exit 1
zero=$(timeout 5 llubi --undef-behavior=zero "$f" 2>/dev/null) || exit 1
[ "$src" = "$zero" ] || exit 1              # 換一種 undef 取值就變：讀到未初始化
[ -n "$src" ] && [ "$src" != "$tgt" ]
```

```
$ chmod +x interesting.sh
$ llvm-reduce --test=./interesting.sh big.ll -o reduced.ll
...
Done reducing! Reduced testcase: reduced.ll
```

```llvm
define i32 @tag(i24 %0) {
  %2 = sub i24 0, %0
  %3 = and i24 %0, %2
  %4 = call i24 @llvm.ctlz.i24(i24 %3, i1 true)
  %5 = zext i24 %4 to i32
  %6 = xor i32 %5, 23
  ret i32 %6
}

define i32 @main() {
  %1 = call i32 @tag(i24 16384)
  %2 = call i32 (ptr, ...) @printf(ptr @.str, i32 %1)
  ret i32 0
}
```

迴圈、雜湊、陣列全部消失，連觸發的輸入 16384（`0x4000`）都留在呼叫端。這次縮減在同機有其他工作時花了約 9 分鐘；時間幾乎都用在反覆啟動 `opt` 和 `llubi`。縮之前先把管線縮成單一 pass（這裡是 `instcombine`），每次判定才會快。

判定腳本還有三個要點：

- **設時限與記憶體上限**。刪掉迴圈的遞增指令就會產生無窮迴圈，這種候選一定會出現。
- **判定要穩定**。同一個檔案兩次執行必須給同樣答案。
- **一次只抓一種症狀**。找當機時比對錯誤訊息，不要只看「有沒有失敗」。

## 第四步：讀懂它，再讀修正

看 InstCombine 做了什麼：

```
$ opt -disable-output -passes=instcombine -print-changed=diff-quiet \
      -filter-print-funcs=tag reduced.ll
*** IR Dump After InstCombinePass on tag ***

-  %2 = sub i24 0, %0
-  %3 = and i24 %0, %2
-  %4 = call i24 @llvm.ctlz.i24(i24 %3, i1 true)
-  %5 = zext i24 %4 to i32
-  %6 = xor i32 %5, 23
-  ret i32 %6
+  %2 = call range(i24 0, 25) i24 @llvm.cttz.i24(i24 %0, i1 true)
+  %3 = zext nneg i24 %2 to i32
+  ret i32 %3
```

`ctlz` 數前面的零，`cttz` 數後面的零。`x & -x` 只剩一個 1，這時兩者互補：`ctlz + cttz = 位寬 - 1`。規則想用的等式是：

```
ctlz(p) ^ (BW - 1)  =  (BW - 1) - ctlz(p)  =  cttz(p)      BW 是位寬
          ^^^^^^^^
          這一步需要 BW - 1 的二進位全是 1
```

BW 為 32 時，`BW - 1 = 31 = 0b11111`，用 XOR 等於做減法，不會借位。BW 為 24 時，`23 = 0b10111`，第 3 個位元是 0。`ctlz` 的第 3 個位元一旦是 1，也就是落在 8 到 15，結果就錯：

```
$ python3 -c "print([k for k in range(24) if k ^ 23 != 23 - k])"
[8, 9, 10, 11, 12, 13, 14, 15]
```

我們的輸入 `ctlz = 9`，正好在裡面。

這是一個真實的 bug：[llvm/llvm-project#233232](https://github.com/llvm/llvm-project/issues/233232)，2026-10-17 回報，回報者註明測資來自 fuzzer。[PR #233746](https://github.com/llvm/llvm-project/pull/233746) 在三天後合併，修正只加了一個前提：

```diff
+      // The bit width must be a power of two so BW - 1 is an all-ones mask.
       auto *II = dyn_cast<IntrinsicInst>(Op0);
-      if (II && II->hasOneUse() && *RHSC == Ty->getScalarSizeInBits() - 1) {
+      if (II && II->hasOneUse() && isPowerOf2_32(Ty->getScalarSizeInBits()) &&
+          *RHSC == Ty->getScalarSizeInBits() - 1) {
```

PR 同時加入 `i24`、`i33` 和向量 `<2 x i24>` 的測試。23.1.8 在 2026-12-15 發布，本機實測仍能重現，可見主線的修正不一定會進入維護版本。

這個案例有三個值得帶走的教訓：

1. **註解寫的是特例**。原始碼註解是 `ctlz(i32 X) ^ 31 --> cttz(X)`，在 32 位元成立。規則卻套用到任意位寬。
2. **罕見型別是 bug 的溫床**。C23 的 `_BitInt(24)` 讓 `i24` 從最佳化器內部的中間產物，變成使用者寫得出來的東西。
3. **同一個錯會成群出現**。同一批回報裡還有 `ceil(log2)` 與 rotate 規則漏掉「位寬是 2 的冪」的問題。找到一個時，順手搜尋同樣的模式。

## 錯在後端時長什麼樣子

不是每個 miscompile 都在 IR 階段。[#234278](https://github.com/llvm/llvm-project/issues/234278) 是 x86 後端的錯誤，在 23.1.8 也能重現：

```c
#include <stdio.h>
typedef short v8s __attribute__((vector_size(16)));
typedef long long v8l __attribute__((vector_size(64)));
typedef unsigned long long v8ul __attribute__((vector_size(64)));

/* 先符號擴展到 64 位元再相乘，最後做邏輯右移 16 */
__attribute__((noinline)) void mulh(const v8s *a, const v8s *b, v8ul *out) {
    v8l p = __builtin_convertvector(*a, v8l) * __builtin_convertvector(*b, v8l);
    *out = (v8ul)p >> 16;
}

int main(void) {
    v8s a = {-1, -108, 300, -32768, 7, -2, 12345, -30000};
    v8s b = {108, 1, -200, -32768, 9, 3, -2, 30000};
    v8ul r;
    mulh(&a, &b, &r);
    for (int i = 0; i < 8; i++) printf("%llx ", r[i]);
    puts("");
}
```

```
$ clang -O0 mulh.c -o mulh && ./mulh
ffffffffffff ffffffffffff ffffffffffff 4000 0 ffffffffffff ffffffffffff ffffffffca5b
$ clang -O2 mulh.c -o mulh && ./mulh
ffff ffff ffff 4000 0 ffff ffff ca5b
$ gcc -O2 mulh.c -o mulh && ./mulh
ffffffffffff ffffffffffff ffffffffffff 4000 0 ffffffffffff ffffffffffff ffffffffca5b
```

以第一個元素為例，`-1 * 108 = -108`。符號擴展到 64 位元後右移 16，應該剩 48 個 1，也就是 `ffffffffffff`。後端改用 `pmulhw`（只取 16 位元乘積的高半），再補零到 64 位元，於是第 16 到 47 位元遺失。

這種情況下，IR 本身沒有錯：把 `opt -O2` 之後的 IR 交給 `llubi`，八個數字全對。（`llubi` 印完後會停在不認得的 `putchar`，不影響判讀。）判斷方法是比較「`llubi` 執行最終 IR」和「實際執行機器碼」：前者對、後者錯，問題就在 `llc` 之後。

## 對比與取捨

| 方法 | 回答什麼問題 | 優點 | 限制 |
|---|---|---|---|
| Sanitizer | 這次執行有沒有某類 UB | 快，能跑大程式 | 每種只抓一類；最佳化可能先刪掉證據 |
| `-fwrapv` 等旗標 | 差異是否來自某個假設 | 一個旗標就能試 | 只是間接證據 |
| 換一個編譯器 | 誰和誰一致 | 不需要懂 LLVM | 都不懂新語法時無法用，例如 gcc 11 沒有 `_BitInt` |
| `llubi` | 這份 IR 的正確輸出是什麼 | 追蹤 poison 與 undef | 比原生執行慢很多；外部函式支援有限 |
| `opt-bisect-limit` | 哪個 pass 讓錯誤顯現 | 全自動 | 只涵蓋可跳過的 pass |
| `llvm-reduce` | 最小的重現範例是什麼 | 成果可以直接貼到 issue | 判定腳本寫錯就會滑走 |

為什麼不一開始就縮小？因為縮小工具會放大判定的漏洞。沒有先排除 UB，它最喜歡的產物就是一段 UB 程式。先判定、再定位、最後縮小，每一步都讓下一步更便宜。

## 踩雷集錦

1. **「-O0 對、-O2 錯，所以是編譯器的 bug」**：這只證明兩者不同。本章的 `ub.c` 也是這樣，錯的是程式。先排除 UB。
2. **「sanitizer 沒報告就沒有 UB」**：它只檢查有插樁的種類、有執行到的路徑，而且要在最佳化刪掉證據之前。本章的 MSan 在 `-O1` 就漏掉了。
3. **「bisect 指到的 pass 就是有 bug 的 pass」**：它是讓錯誤顯現的 pass。前面的 pass 可能留下不成立的旗標。
4. **「縮到最小就能直接回報」**：縮完要重新檢查最小範例有沒有 UB，並確認它和原本的症狀相同。
5. **「加一行 printf 後正常，所以是記憶體問題」**：`printf` 會改變 inlining 與別名資訊，也能讓 miscompile 消失。觀察本身就會改變最佳化結果。

## 進階：寫一份別人願意看的 bug report

維護者通常期待看到這些內容：

- 最小 IR，加上確切命令，例如 `opt -passes=instcombine -S repro.ll`。
- 期望輸出與實際輸出，以及**為什麼**期望輸出是對的。
- [Alive2](./36-translation-validation.md) 的反例連結。它同時證明來源沒有 UB。
- 版本或 commit。先在最新主線上試一次，舊版本的 bug 可能已經修好。
- 搜尋過既有的 issue，用 pass 名稱加規則特徵當關鍵字。

若懷疑是某次更新造成的，還可以對 **LLVM 的 commit** 做二分搜尋。每一步都要重建編譯器，所以留到範例縮小之後再做。

## 動手練習

1. 把 `ctlz.c` 的位寬改成 32、常數改成 31，確認 `-O0` 與 `-O2` 一致。再試 `_BitInt(20)` 與 19，先猜哪些 `ctlz` 值會出錯，用一行 Python 驗證，然後挑一個會觸發的輸入。
2. 把 `ub.c` 的三個函式各自修好：溢位用 `__builtin_add_overflow`、`found` 給初值 `n`、型別轉換改用 `memcpy`。修完後 `-O0` 與 `-O2` 應該相同。
3. 拿掉 `interesting.sh` 裡檢查 undef 的兩行，重跑 `llvm-reduce`，看它滑到哪裡。

<details>
<summary>第 1 題的提示</summary>

`19 = 0b10011`，第 2、3 個位元是 0。`[k for k in range(20) if k ^ 19 != 19 - k]` 給出 4 到 15。輸入 `0x8000` 的 `ctlz` 是 4，實測 `-O0` 得到 23，`-O2` 得到 15。

</details>

## 本章重點整理

- Miscompile 的定義是「沒有 UB 的程式，得到錯的結果」，所以第一步一定是排除 UB。
- `opt-bisect-limit` 靠的是「少跑最佳化不該改變結果」，用二分搜尋找出讓錯誤顯現的 pass。
- 縮小工具只忠於判定腳本。腳本漏掉 UB，就會得到與原問題無關的範例。
- 真實的 miscompile 常常不是演算法錯，而是**規則少寫一個前提**。

## 自我檢核

- [ ] 不看筆記，畫出從「輸出不同」到「最小範例」的流程，並說明每一步排除了什麼。
- [ ] 為什麼 MSan 在 `-O1` 會漏掉未初始化讀取？你會怎麼安排檢查順序？
- [ ] 同事說 bisect 指到 GVN，所以 GVN 有 bug。你會請他再確認什麼？
- [ ] 用自己的話解釋 `k ^ 31 = 31 - k` 為什麼成立，換成 23 為什麼不成立。
- [ ] 什麼時候**不**該用 `opt-bisect-limit`？

## 延伸閱讀

### 官方文件

- **[Using -opt-bisect-limit to debug optimization errors](https://llvm.org/docs/OptBisect.html)** — LLVM 文件
  - **讀哪裡**：整頁，重點是「Bisection Index Values」與「Example Usage」兩節。
  - **學到什麼**：編號如何產生、和 LTO 併用時怎麼傳旗標。
  - **前提**：本章的二分搜尋流程。
- **[llvm-reduce](https://llvm.org/docs/CommandGuide/llvm-reduce.html)** — LLVM 文件
  - **讀哪裡**：開頭的說明與 `--delta-passes`、`--test-arg` 等選項。
  - **學到什麼**：縮減卡住時，可以指定只跑某些縮減步驟。
  - **前提**：會寫判定腳本。

### 真實案例

- **[#233232 的 issue](https://github.com/llvm/llvm-project/issues/233232) 與 [修正 PR #233746](https://github.com/llvm/llvm-project/pull/233746)**
  - **讀哪裡**：issue 的重現指令與 suggested fix；PR 的 `xor.ll` 測試。
  - **學到什麼**：一份好的回報包含最小 IR、Alive2 反例與根因；修正如何同時補上三種測試。
  - **前提**：讀得懂 LLVM IR。

### 論文

- **[Test-Case Reduction for C Compiler Bugs](https://users.cs.utah.edu/~regehr/papers/pldi12-preprint.pdf)** — Regehr 等，PLDI（2012）
  - **核心貢獻**：提出 C-Reduce，說明通用 delta debugging 為什麼會產生 UB，以及如何在縮減過程中避開。
  - **讀哪裡**：第 1、2 節與評估結果；轉換規則的細節可以跳過。
  - **和本章的關聯**：本章的 bug slippage 就是它要解決的主要問題。

這一章的 bug 是別人找到、我們拿來解剖的。下一章換我們主動去找。

→ [Ch 35 — 編譯器 fuzzing：Csmith、YARPGen、EMI](./35-compiler-fuzzing.md)
