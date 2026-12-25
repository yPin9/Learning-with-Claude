# Ch 38 — 最佳化破壞安全性：消失的 memset、constant-time、Spectre

> **目標**：能用組語確認「清除金鑰」、「固定時間」、「邊界檢查」這三種安全寫法是否還在，並為每一種選出有效的對策，知道它保證到哪裡為止。

> **環境**：clang 23.1.8、gcc 11.4、glibc 2.35，x86-64，WSL2 Ubuntu 22.04，Ryzen 7 5700G。

## 為什麼需要這個？

[Ch 37](./37-jit-vulnerabilities.md) 的編譯器有 bug。這一章的編譯器**每一步都正確**，程式的安全性還是不見了。

C 標準只要求編譯器保留**可觀察行為（observable behavior）**：volatile 存取、輸出入、程式結束時的檔案內容。執行多久、記憶體裡殘留什麼、CPU 猜測執行了什麼，都不在清單上。

所以下面三句話，編譯器一句都沒聽到：

- 「這塊記憶體用完要清乾淨。」
- 「這段程式的時間不能和金鑰有關。」
- 「即使預測錯誤，也不能讀那個位址。」

這不是新問題。GCC 在 2002 年就有人回報 `memset` 清除密碼的程式碼被刪掉（[bug 8537](https://gcc.gnu.org/bugzilla/show_bug.cgi?id=8537)）。2017 年 Yang 等人檢查 11 個安全相關專案，只有 3 個的清除函式既有效、又在專案內一致使用。

## 先建立直覺：只看成品的承包商

你請承包商裝修，合約寫著「完工後的房子要長這樣」。承包商拿到這張清單後，會省掉所有**不影響成品**的工作：

```
  你的要求                          承包商的判斷
  「拆屋前先把牆擦乾淨」            房子都要拆了，擦牆沒有差別 → 不做
  「每間房間都花一樣久，            合約沒提到時間 → 空房間直接跳過
    不要讓鄰居猜到哪間有東西」
  「門牌超過 100 就擋下來」         合約保證門牌不超過 100 → 不裝
```

承包商完全履約。問題在於合約裡沒有寫出你真正在意的事。解法也只有兩種：**把要求寫進合約**，或**讓承包商看不出這件事可以省**。

這個比喻的限制是：承包商知道自己省了什麼，你可以去問。編譯器通常不會告訴你，要自己看組語。

## 一、消失的 memset

```c
#define _DEFAULT_SOURCE
#include <stddef.h>
#include <string.h>

void derive(unsigned char *key, size_t n);      /* 由別的檔案提供 */
int  check(const unsigned char *key, size_t n);

int login_memset(void) {
    unsigned char key[32];                      /* 256 位元金鑰 */
    derive(key, sizeof key);
    int ok = check(key, sizeof key);
    memset(key, 0, sizeof key);
    return ok;
}

int login_explicit(void) {
    unsigned char key[32];
    derive(key, sizeof key);
    int ok = check(key, sizeof key);
    explicit_bzero(key, sizeof key);            /* glibc 2.25+ */
    return ok;
}

int login_barrier(void) {
    unsigned char key[32];
    derive(key, sizeof key);
    int ok = check(key, sizeof key);
    memset(key, 0, sizeof key);
    __asm__ __volatile__("" : : "r"(key) : "memory");   /* 假裝有人讀 key */
    return ok;
}
```

三個函式都想在返回前清除堆疊上的金鑰。看 `clang -O2` 的結果：

```
$ clang -O2 -c wipe.c -o wipe.o
$ llvm-objdump -d -r --no-show-raw-insn --no-leading-addr -M intel wipe.o
<login_memset>:
    push  rbx
    sub   rsp, 0x20
    ...
    call  ...                      R_X86_64_PLT32  derive-0x4
    ...
    call  ...                      R_X86_64_PLT32  check-0x4
    add   rsp, 0x20
    pop   rbx
    ret
```

`memset` 完全消失。金鑰留在已釋放的堆疊上，等著被下一個有未初始化變數的函式讀到，或被 core dump 收走。

### 底層機制：dead store elimination

用 `-print-changed` 可以看到是誰做的：

```
*** IR Dump After InstCombinePass on login_memset ***
  call void @llvm.memset.p0.i64(ptr noundef nonnull align 16 dereferenceable(32) %1, i8 0, i64 32, i1 false)
*** IR Dump After DSEPass on login_memset ***
                                              （從這裡開始沒有 memset）
```

**Dead store elimination（DSE）**刪除「寫了之後沒人讀」的寫入。推理過程是：

1. `key` 是區域變數，函式返回後生命期結束。
2. `memset` 之後，到生命期結束前，沒有任何讀取。
3. 所以這次寫入不影響可觀察行為，刪除。

每一步都對。不是只有堆疊會這樣，`free` 前的清除也一樣：

```c
memset(p, 0, 64);
free(p);              /* clang 與 gcc 的 -O2 都刪掉上一行 */
```

### 對策

| 做法 | 原理 | 可用範圍 |
|---|---|---|
| `explicit_bzero(p, n)` | 函式庫保證不會被省略 | glibc 2.25 起、BSD；非 ISO C |
| `memset_explicit(p, 0, n)` | C23 標準函式，語意相同 | glibc 2.43 起；本機 2.35 沒有 |
| `memset` + 空 asm | 告訴編譯器「有人會讀這塊記憶體」 | GCC、Clang |
| volatile 函式指標 | 編譯器不知道呼叫的是誰 | 可攜，但標準未保證 |
| `-fno-builtin-memset` | 編譯器不再認識 `memset` | 整個檔案受影響 |

`login_barrier` 的結果最有意思。寫入還在，而且被展開成兩條指令，沒有函式呼叫的成本：

```
    call  ...                      R_X86_64_PLT32  check-0x4
    xorps   xmm0, xmm0
    movaps  xmmword ptr [rsp], xmm0
    movaps  xmmword ptr [rsp + 0x10], xmm0
    add   rsp, 0x20
```

那行 asm 是空的，不產生任何指令。它的作用是合約：`"r"(key)` 表示 asm 拿到了指標，`"memory"` 表示它可能讀寫記憶體。兩者**都要寫**。

Yang 等人指出，只寫 `"memory"`、不傳指標的版本（當時 Kerberos 的做法）在 clang 上可能失效。我們實測了兩種情況：

| 只寫 `"memory"`，不傳指標 | clang 23 -O2 | gcc 11 -O2 |
|---|---|---|
| `key` 的位址曾傳給外部函式（如 `derive(key)`） | 保留清除 | 保留清除 |
| `key` 的位址從未離開函式（例如運算全被 inline） | **刪除清除** | 保留清除 |

第二列的理由是：asm 不可能知道一個從未外流的位址，所以它讀不到 `key`。這種 bug 平時不出現，等到某天外部函式被 inline 才發作。

### 這些對策保證到哪裡為止

它們只保證**那一塊記憶體**被寫成 0。金鑰的其他副本不在範圍內：

- 暫存器裡的值，以及暫存器不夠時 spill 到堆疊的副本。你在 C 裡沒有名字可以指它們。
- 傳值給別的函式時複製出來的結構。
- 被換出到 swap，或寫進 core dump 的頁面。

Clang 有 `-fzero-call-used-regs=` 可以在函式返回時清暫存器，處理第一項的一部分。真正高風險的金鑰要靠架構隔離，例如放在另一個程序或硬體裡。

## 二、固定時間變成了分支

密碼學程式要求 **constant-time**：執行的指令序列與存取的位址，都不能依賴秘密。否則攻擊者量時間就能推回金鑰。

標準寫法是用遮罩代替 `if`：

```c
#include <stddef.h>
#include <stdint.h>

/* 先掃完全部再回傳：時間不該和第幾個位元組不同有關 */
int ct_equal(const uint8_t *a, const uint8_t *b, size_t n) {
    uint8_t diff = 0;
    for (size_t i = 0; i < n; i++)
        diff |= a[i] ^ b[i];
    return diff == 0;
}

/* bit 為 0 或 1；用遮罩選值，原始碼沒有分支 */
uint32_t ct_select(uint32_t bit, uint32_t x, uint32_t y) {
    uint32_t mask = -bit;
    return (x & mask) | (y & ~mask);
}

/* 選到之後還要做一次記憶體讀取 */
uint32_t ct_load(int secret, const uint32_t *t, const uint32_t *u) {
    uint32_t m = -(uint32_t)(secret != 0);
    return (*t & m) | (*u & ~m);
}

/* 逐位元累加：有秘密位元才加 */
uint64_t ct_mac(uint64_t k, const uint64_t *v) {
    uint64_t s = 0;
    for (int i = 0; i < 64; i++)
        s += v[i] & -((k >> i) & 1);
    return s;
}
uint64_t cond_add(uint64_t acc, const uint64_t *v, int secret) {
    uint64_t t = 0;
    for (int i = 0; i < 4; i++) t += v[i] * v[i];
    return acc + (secret & 1) * t;
}
```

`ct_mac` 逐位元看金鑰 `k`。原始碼裡沒有 `if`、沒有 `?:`。看編譯結果：

```
$ clang -O2 -fno-vectorize -fno-unroll-loops -c ct.c     # 關掉展開，方便閱讀
<ct_mac>:
    xor  eax, eax
    xor  ecx, ecx
    jmp  0x80
    ...
    mov  rdx, qword ptr [rsi + 8*rcx]   # 0x70：位元是 1 才會來這裡讀 v[i]
    add  rax, rdx                       # 0x74
    inc  rcx
    cmp  rcx, 0x40
    je   0x8a
    bt   rdi, rcx                       # 0x80：測試金鑰的第 i 個位元
    jb   0x70                           # 依照金鑰跳躍！
    xor  edx, edx
    jmp  0x74
    ret
```

`jb 0x70` 是一個**依賴金鑰位元的條件跳躍**。這不是 -O2 特有的，`-O1`、`-Oz` 和預設的 `-O2` 都有。

### 底層機制：兩步，每一步都合理

**第一步在 IR**。InstCombine 認出 `x & -(bit)` 等於「bit 是 1 就取 x，否則取 0」，改寫成 `select`：

```llvm
%10 = and i64 %9, %0                    ; k & (1 << i)
%11 = icmp eq i64 %10, 0
%12 = select i1 %11, i64 0, i64 %8      ; %8 = v[i]
```

這本身沒有洩漏。`select` 可以編譯成無分支的 `cmov`。

**第二步在後端**。x86 後端有一個 pass 叫 cmov conversion，它估計迴圈裡的 `cmov` 換成分支會不會更快。`cmov` 要等兩邊的資料都到齊，預測正確的分支不用等。這裡它決定換。

關掉第二步來驗證：

```
$ clang -O2 -fno-vectorize -fno-unroll-loops -mllvm -x86-cmov-converter=false -c ct.c
    bt      rdi, rdx
    mov     r8, qword ptr [rsi + 8*rdx]
    cmovae  r8, rcx
    add     rax, r8
```

分支沒了。根本問題是 IR 沒有地方記錄「這個值是秘密，不要拿來分支」。InstCombine 改寫的當下，作者的意圖就遺失了。

### 量得出來嗎？

用三組金鑰計時：全 0、全 1、亂數。

```
ct_mac         全0   23.5 ns  全1   36.3 ns  亂數  166.6 ns     ← 有分支
ct_mac_fixed   全0   33.6 ns  全1   32.5 ns  亂數   31.6 ns
```

> 條件：每次呼叫處理 64 個位元，1024 把金鑰輪替，每組 20 萬次呼叫、重複 15 次取最小。`-O2 -fno-vectorize -fno-unroll-loops`，用 `flock` 獨占執行，WSL2。不同次執行的絕對值會浮動約兩成到五成，但亂數金鑰的 `ct_mac` 每次都慢數倍。

亂數金鑰慢了 4 倍以上，因為分支預測器猜不中。時間**直接反映金鑰的內容**。

這不是玩具才有的問題。2024 年公開的 [clangover](https://github.com/antoonpurnal/clangover) 指出，後量子演算法 Kyber 參考實作的 `poly_frommsg` 用同樣的遮罩寫法，被 Clang 15 到 18 在某些最佳化選項下編譯成依賴秘密的分支，作者用端到端計時還原了金鑰。原始碼經過嚴格審查，問題只存在於組語。

### 另一種洩漏：位址

`ct_load` 沒有分支，但看它的組語：

```
<ct_load>:
    test   edi, edi
    cmove  rsi, rdx                # 依秘密選「指標」
    mov    eax, dword ptr [rsi]    # 只讀其中一個位址
```

原始碼是兩個位址都讀，再用遮罩選值。編譯器改成先選位址、只讀一次。結果相同，但哪一條 cache line 被載入取決於秘密，這是快取側通道的典型來源。所以**只搜尋 `j` 開頭的指令是不夠的**。

### 對策：value barrier

```c
#include <stdint.h>

/* 讓最佳化器看不出值的來源：空的 asm 宣稱自己讀寫了 v */
static inline uint64_t value_barrier(uint64_t v) {
    __asm__("" : "+r"(v));
    return v;
}

uint64_t ct_mac_fixed(uint64_t k, const uint64_t *v) {
    uint64_t s = 0;
    for (int i = 0; i < 64; i++)
        s += v[i] & value_barrier(-((k >> i) & 1));
    return s;
}
```

空 asm 的 `"+r"` 宣稱自己會讀取並改寫 `v`。編譯器從此不知道 `v` 只可能是 0 或全 1，無法改寫成 `select`：

```
    bt   rdi, rcx
    mov  edx, 0x0
    sbb  rdx, rdx                       # rdx = 0 或全 1，沒有分支
    and  rdx, qword ptr [rsi + 8*rcx]   # 每次都讀記憶體
    add  rax, rdx
```

這是主流密碼學函式庫採用的手法。它仍然是「讓編譯器看不懂」，不是「告訴編譯器要求」。換編譯器版本後必須重新檢查。

gcc 11 對這份程式碼在 `-O2` 下沒有產生分支。這**不是** gcc 比較安全的證據，它只說明同一份原始碼在不同編譯器下的結果不同。

## 三、被刪掉的檢查

第三類是檢查本身寫法有 UB。[Ch 8](./08-ub-poison-freeze.md) 講過原理，這裡看後果：

```c
#include <limits.h>
#include <stddef.h>

struct sock { int state; int fd; };

int len_ok(int off, int len) {
    if (off < 0 || len < 0) return 0;
    if (off + len < off) return 0;       /* 想擋溢位：有號溢位是 UB */
    return 1;
}
int len_ok_fixed(int off, int len) {
    int end;
    if (off < 0 || len < 0) return 0;
    return !__builtin_add_overflow(off, len, &end);
}
int sock_state(struct sock *s) {
    int st = s->state;                   /* 先解參考 */
    if (!s) return -1;                   /* 再檢查，太晚了 */
    return st;
}
int ptr_ok(const char *p, const char *end, size_t len) {
    if (p + len < p) return 0;           /* 指標溢位也是 UB */
    return p + len <= end;
}
int ptr_ok_fixed(const char *p, const char *end, size_t len) {
    return len <= (size_t)(end - p);
}
```

| 函式 | 原本想擋 | -O2 的結果 | 編譯器的理由 |
|---|---|---|---|
| `len_ok` | 相加溢位 | 只剩兩個正負號檢查 | 有號溢位是 UB，非負數相加不會變小 |
| `sock_state` | 空指標 | 只剩 `mov eax, [rdi]; ret` | 已經解參考過，所以不是空的 |
| `ptr_ok` | 指標繞回 | 那行檢查消失 | 指標運算超出物件是 UB |

`sock_state` 的形狀有歷史原型。2009 年 Linux 2.6.30 的 TUN 驅動程式先寫 `sk = tun->sk`，再檢查 `if (!tun)`。GCC 刪掉了檢查，配合當時可以把位址 0 映射成合法記憶體的條件，成為一個本機提權漏洞。Linux 核心後來固定使用 `-fno-delete-null-pointer-checks`。

### 正確的寫法

原則是**在溢位發生之前檢查**，不要在發生之後補救：

```c
if (__builtin_add_overflow(off, len, &end)) return 0;   /* C23 有 ckd_add */
return len <= (size_t)(end - p);                        /* 比長度，不比指標 */
```

`len_ok_fixed` 會編譯成 `add; setno`，直接用 CPU 的溢位旗標，成本很低。

### 用旗標補救？要用對

`-fwrapv` 把有號溢位定義成繞回。實測加上 `-fwrapv -fno-delete-null-pointer-checks`：

- `len_ok`、`sock_state` 的檢查回來了。
- **`ptr_ok` 的檢查仍然消失**。

指標溢位由另一個旗標 `-fwrapv-pointer` 控制，加上它才會回來。以為 `-fwrapv` 涵蓋一切是常見的誤解。

警告也不可靠。`clang -Wall -Wextra` 只對 `ptr_ok` 發出警告（`-Wtautological-compare`，預設就開），`len_ok` 與 `sock_state` 都沒有任何提示。

## 四、Spectre：檢查還在，CPU 沒理它

```c
#include <stddef.h>
#include <stdint.h>

uint8_t table[16], probe[256 * 512];     /* 512：讓不同值落在不同 cache line */
size_t table_len = 16;

uint8_t victim(size_t i) {
    if (i < table_len)
        return probe[table[i] * 512];
    return 0;
}

/* 用資料相依把索引夾在範圍內：預測錯了，idx 也會變 0 */
uint8_t victim_masked(size_t i) {
    if (i < table_len) {
        size_t mask;
        __asm__("cmp %2, %1\n\tsbb %0, %0"     /* i < len 時 CF=1，mask = 全 1 */
                : "=r"(mask) : "r"(i), "r"(table_len) : "cc");
        return probe[table[i & mask] * 512];
    }
    return 0;
}
```

`victim` 的組語完全正確，邊界檢查還在：

```
<victim>:
    cmp    rdi, qword ptr [rip]        # i 與 table_len 比較
    jae    0x23
    lea    rax, [rip]
    movzx  eax, byte ptr [rdi + rax]   # table[i]
    shl    eax, 0x9
    lea    rcx, [rip]
    movzx  eax, byte ptr [rax + rcx]   # probe[...]
    ret
```

問題在 CPU。`table_len` 還沒從記憶體載入時，CPU 先**預測** `jae` 不跳，往下執行。`i` 若越界，它會推測性地讀到不該讀的位元組，再用那個值當索引碰一條 cache line。之後發現猜錯，暫存器全部復原，但 **cache 的狀態沒有復原**。之後量哪一條 cache line 比較快，就知道那個位元組。這是 **Spectre v1（bounds check bypass）**。

所以單看架構層的語意，程式沒有錯。C 的抽象機器裡沒有「推測執行」這回事。

### 對策一：索引遮罩

`victim_masked` 在檢查之後，用**資料相依**把索引夾住：

```
    cmp  rdi, rax
    sbb  rax, rax         # i < len 時為全 1，否則為 0
    and  rax, rdi         # 越界時索引變成 0
```

CPU 會預測分支，但在這裡不會猜 `sbb` 的結果，必須等比較完成。預測錯誤時索引是 0，讀不到秘密。Linux 核心的 `array_index_nospec` 用的就是這個想法。

為什麼要寫成 asm？如果寫成 C，編譯器會發現「已經在 `if (i < len)` 裡面了，遮罩必定全 1」，把它刪掉。又是同一個故事。

### 對策二：Speculative Load Hardening

SLH 讓編譯器自動處理整個檔案：

```
$ clang -O2 -mspeculative-load-hardening -c spectre.c
<victim>:
    mov    rcx, rsp
    mov    rax, -0x1
    sar    rcx, 0x3f              # 從 rsp 最高位取出「呼叫者是否猜錯」
    cmp    rdi, qword ptr [rip]
    jae    0x3b
    cmovae rcx, rax               # 走到這裡但條件不成立 → 猜錯了，rcx = 全 1
    lea    rax, [rip]
    movzx  eax, byte ptr [rdi + rax]
    shl    eax, 0x9
    or     rax, rcx               # 猜錯時，把讀到的值蓋成全 1
    ...
    shl    rcx, 0x2f
    or     rsp, rcx               # 把狀態藏進 rsp，傳給呼叫者
    ret
```

`rcx` 是**毒化狀態**：正常是 0，一旦推測走錯路就變成全 1，之後所有載入的值都被 `or` 蓋掉。狀態用堆疊指標的高位元跨函式傳遞，不必改呼叫慣例。

代價不小。LLVM 文件估計，相對於沒有防護的程式，負擔大約 10% 到 50%，多數大型應用在 30% 以下。所以實務上多半只在碰得到秘密的程式碼使用，clang 也提供函式層級的屬性 `__attribute__((speculative_load_hardening))`。

## 對比與取捨

| 威脅 | 失去的性質 | 首選對策 | 怎麼驗證 |
|---|---|---|---|
| 清除被刪 | 記憶體內容 | `explicit_bzero` / `memset_explicit` | 看組語；找 DSE |
| 秘密分支、位址 | 時間 | 經審查的函式庫 + value barrier | 組語、統計計時、動態追蹤 |
| 檢查被刪 | 控制流 | 改寫成沒有 UB 的檢查 | UBSan、組語 |
| 推測執行 | 微架構狀態 | 索引遮罩；高風險區用 SLH | 專用分析工具 |

為什麼不直接用 `-O0`？三個理由。沒有任何保證說 `-O0` 會保留這些性質；它的額外堆疊副本反而讓秘密散布更廣；而且發布版本終究會開最佳化，測試的不是出貨的東西。

**根本解法是讓意圖進入語言和 IR**。`memset_explicit` 進入 C23 是一個成功案例。固定時間的選擇還沒有標準做法：LLVM 社群討論過專用的 `__builtin_ct_select`，本機的 clang 23.1.8 用 `__has_builtin` 檢查並不支援。

## 踩雷集錦

1. **「原始碼沒有 `if`，所以是 constant-time」**：性質屬於機器碼。每個編譯器版本、旗標、目標架構都要重新檢查。
2. **「加了 `asm("":::"memory")` 就能保住 memset」**：在 clang 上，陣列位址沒有外流時照樣會刪。要把指標當作輸入傳進去。
3. **「把 buffer 宣告成 volatile 就好」**：`memset` 的參數不是 volatile 指標，轉型後就失去效果。要逐位元組透過 volatile 指標寫入才行。
4. **「有 `-fwrapv` 就不怕溢位檢查被刪」**：它不涵蓋指標。
5. **「編譯沒有警告，檢查就還在」**：本章三個被刪的檢查裡，clang 只警告了一個。
6. **「邊界檢查在組語裡，所以安全」**：對推測執行，檢查只是一個可以猜錯的分支。

## 進階：把檢查自動化

人工看組語無法持續。幾個可以放進 CI 的方向：

- **組語斷言**：編譯後用 FileCheck（[Ch 34](./34-miscompile-anatomy.md) 用過）確認某個函式裡沒有條件跳躍。粗糙，但能擋住編譯器升級造成的倒退。
- **統計計時**：[dudect](https://eprint.iacr.org/2016/1123) 對「固定輸入」與「隨機輸入」兩組計時做 t 檢定。它能證明有洩漏，不能證明沒有。
- **動態追蹤**：把秘密標記成「未初始化」，再用 Valgrind 或 MSan 執行。工具原本就會報告「依賴未初始化值的分支或位址」，剛好就是要找的東西。

## 動手練習

1. 編譯下面的程式，確認 `heap_wipe` 的清除消失、`heap_wipe_v` 的還在。解釋 `volatile` 修飾的是什麼。

```c
#include <stdlib.h>
#include <string.h>
void use(char *p);

void heap_wipe(void) {
    char *p = malloc(64);
    if (!p) return;
    use(p);
    memset(p, 0, 64);
    free(p);
}

static void *(*const volatile memset_v)(void *, int, size_t) = memset;
void heap_wipe_v(void) {
    char *p = malloc(64);
    if (!p) return;
    use(p);
    memset_v(p, 0, 64);
    free(p);
}
```

2. 用 `-O1`、`-O2`、`-Oz` 編譯 `ct.c`，寫一行指令找出哪些函式含有條件跳躍。注意 `ct_equal` 有跳躍，那是洩漏嗎？
3. 把 `victim_masked` 的 asm 換成純 C 的遮罩 `size_t mask = -(size_t)(i < table_len);`，看組語裡還剩什麼。

<details>
<summary>提示與答案</summary>

1. `const volatile` 修飾的是**指標變數** `memset_v` 本身。編譯器每次都必須從記憶體重新讀取它，因此不能假設它仍指向 `memset`，也就不知道這個呼叫可以省。組語會出現 `movq memset_v(%rip), %rax` 與 `callq *%rax`。
2. `ct_equal` 的跳躍依賴長度 `n` 與迴圈計數，兩者通常是公開的。constant-time 的定義是「不依賴**秘密**」，不是「完全沒有跳躍」。
3. 在 `if (i < table_len)` 內，編譯器知道條件成立，遮罩會被摺疊掉，組語回到和 `victim` 相同的形狀。這就是必須用 asm 的原因。

</details>

## 本章重點整理

- 編譯器只保留可觀察行為。殘留資料、時間、推測執行都不算。
- 四個案例都沒有編譯器 bug；遺失的是沒有寫進程式的意圖。
- 對策分兩類：把意圖明確說出來（`memset_explicit`、`ckd_add`、SLH），或讓編譯器看不穿（空 asm）。前者較可靠。
- 安全性質要在**最終機器碼**上驗證，而且每次換工具鏈都要重做。

## 自我檢核

- [ ] 不看筆記，寫出 DSE 刪除 `memset` 的三步推理，指出哪一步可以被對策打斷。
- [ ] `ct_mac` 從遮罩變成分支經過哪兩個階段？只關掉其中一個夠不夠？
- [ ] 為什麼 `ct_load` 沒有分支，仍然可能洩漏秘密？
- [ ] 同事說「我們加了 `-fwrapv`，溢位檢查沒問題了」，你會請對方確認什麼？
- [ ] 用自己的話說明索引遮罩為什麼對推測執行有效，而 `if` 沒有。

## 延伸閱讀

### 論文

- **[Dead Store Elimination (Still) Considered Harmful](https://www.usenix.org/system/files/conference/usenixsecurity17/sec17-yang.pdf)** — Yang 等，USENIX Security（2017）
  - **核心貢獻**：整理所有常見的清除技巧，逐一評估可用性與有效性，並檢查 11 個真實專案。
  - **讀哪裡**：第 3 節的技巧總覽，特別是 3.4.3 的 memory barrier；第 5 節挑一個你用過的專案看。
  - **前提**：本章第一節。
- **[What you get is what you C](https://www.cl.cam.ac.uk/~rja14/Papers/whatyouc.pdf)** — Simon、Chisnall、Anderson（2018）
  - **核心貢獻**：主張不要再和編譯器對抗，改為在 Clang/LLVM 裡加入明確的支援，並實作了固定時間選擇與秘密清除。
  - **讀哪裡**：第 1 到 3 節。它把本章的問題統稱為「implicit invariants」。
- **[Spectre Attacks: Exploiting Speculative Execution](https://spectreattack.com/spectre.pdf)** — Kocher 等（2018 公開）
  - **讀哪裡**：背景與 bounds check bypass 的章節，看懂條件分支的例子即可；其他變體可以先跳過。
  - **前提**：知道 cache line 與分支預測（[Ch 17](./17-cache-data-layout.md)）。

### 官方文件

- **[Speculative Load Hardening](https://llvm.org/docs/SpeculativeLoadHardening.html)** — LLVM
  - **讀哪裡**：開頭的背景、「High Level Mitigation Approach」與「Performance Overhead」。
  - **學到什麼**：毒化狀態的設計理由，以及為什麼不用 `lfence` 擋住每個分支。

### 技術文章

- **[Fun with NULL pointers, part 1](https://lwn.net/Articles/342330/)** — Jonathan Corbet（LWN，2009）
  - **為什麼值得讀**：TUN 驅動程式案例的完整說明，展示好幾層防護如何同時失效。

這一章一直在讀編譯器輸出的組語。下一章把這項技能系統化：面對沒有原始碼的最佳化後程式，怎麼認出它原本的樣子？

→ [Ch 39 — 逆向最佳化過的 binary](./39-reversing-optimized-binaries.md)
