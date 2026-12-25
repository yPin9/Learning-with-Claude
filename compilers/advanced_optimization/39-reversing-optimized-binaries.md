# Ch 39 — 逆向最佳化過的 binary

> **目標**：看到最佳化後的組語時，能認出除法 magic number、範圍比較、tail call、jump table、向量化、inlining 與 outlining，並還原出語意等價的 C 程式。

> **環境**：clang 23.1.8、gcc 11.4、llvm-objdump 23.1.8、GNU objdump，x86-64，Intel 語法。沒有特別註明時，組語都是 `clang -O2` 的輸出。

## 為什麼需要這個？

你在一個沒有原始碼的程式裡看到這段：

```
mov   ecx, edi
mov   eax, 0xcccccccd
imul  rax, rcx
shr   rax, 0x23
ret
```

逐條翻譯成 C，會得到「乘以 3435973837，再右移 35」。翻譯完全正確，也完全沒有幫助。作者寫的是 `x / 10`。

前面 38 章都在看編譯器怎麼把好讀的程式改成跑得快的程式。這一章倒過來走。你已經知道有哪些改寫，所以可以把組語當成**改寫後的結果**來辨認，而不是逐條翻譯。

需要這項能力的場合很多：分析惡意程式、檢查函式庫的修補、除錯沒有符號的 crash，或像[上一章](./38-optimization-vs-security.md)那樣確認安全性質是否還在。反編譯器（decompiler）會自動處理一部分，但它也會猜錯，你需要能力判斷它說的對不對。

## 先建立直覺：認得筆跡

還原最佳化像是讀醫生的處方箋。一筆一畫描下來沒有用。看得懂的人是因為認得**常見的縮寫**，再用上下文確認。

```
   組語片段                慣用法辨認              還原
 ┌──────────────┐      ┌───────────────┐     ┌──────────────┐
 │ imul 大常數   │ ───> │ 除以常數       │ ──> │ x / 10       │
 │ shr 0x23     │      └───────┬───────┘     └──────┬───────┘
 └──────────────┘              │                    │
                         用數學驗證常數       重新編譯，和原始組語比對
```

有兩件事一定還原不了：

- **沒有留下痕跡的東西**：變數名稱、註解、被刪掉的程式碼。
- **多對一的改寫**：`x * 2`、`x + x`、`x << 1` 會變成同一條指令。

所以目標是「語意等價、讀得懂」，不是找回原本的字元。

## 材料

整章使用同一個檔案。建議先不要看下面的組語，自己編譯一次：

```c
#include <stddef.h>
#include <stdint.h>

/* 除以常數 */
uint32_t div10(uint32_t x)  { return x / 10; }
uint32_t div7(uint32_t x)   { return x / 7; }
int32_t  sdiv10(int32_t x)  { return x / 10; }
int32_t  sdiv8(int32_t x)   { return x / 8; }
uint32_t mod10(uint32_t x)  { return x % 10; }
int      by3(uint32_t x)    { return x % 3 == 0; }

/* 乘常數、範圍判斷、rotate */
uint64_t mul45(uint64_t x)  { return x * 45; }
int is_digit(int c)         { return c >= '0' && c <= '9'; }
int is_vowel(unsigned char c) {
    return c == 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u';
}

/* 被 inline 的輔助函式 */
static uint32_t fold(uint32_t h, uint8_t b) { return (h ^ b) * 16777619u; }  /* FNV-1a 質數 */
uint32_t fnv(const uint8_t *p, size_t n) {
    uint32_t h = 2166136261u;                                               /* FNV-1a 起始值 */
    while (n--) h = fold(h, *p++);
    return h;
}

/* tail call */
int  emit(int kind, long value);
int  emit_long(long v) { return emit(2, v + 1); }

/* 尾遞迴變迴圈 */
uint64_t gcd(uint64_t a, uint64_t b) { return b ? gcd(b, a % b) : a; }

/* switch */
int op_cost(int op) {
    switch (op) {
    case 0: return emit(0, 10);
    case 1: return emit(1, 11) + 1;
    case 2: return emit(5, 12) * 3;
    case 3: return emit(7, 13) - 9;
    case 4: return emit(9, 14) ^ 5;
    case 6: return emit(8, 15) | 4;
    default: return -1;
    }
}
int days(int m) {
    switch (m) {
    case 2: return 28;
    case 4: case 6: case 9: case 11: return 30;
    case 1: case 3: case 5: case 7: case 8: case 10: case 12: return 31;
    default: return 0;
    }
}

/* 向量化 */
int32_t sum(const int32_t *a, size_t n) {
    int32_t s = 0;
    for (size_t i = 0; i < n; i++) s += a[i];
    return s;
}
```

```bash
clang -O2 -c puzzle.c -o puzzle.o
llvm-objdump -dr --no-show-raw-insn -M intel puzzle.o
```

`-r` 會顯示 relocation。對 `.o` 檔它很重要：外部呼叫的目標都還沒填，沒有 `-r` 就看不到函式名稱。

## 一、算術：看到怪常數，先想除法

### 無號除法

`x / 10` 的原理是乘以倒數：`0xcccccccd / 2^35 ≈ 0.1`。

Granlund 與 Montgomery 在 1994 年說明了怎麼選乘數與位移，保證對**所有**輸入都精確。要還原除數，把它反過來算：

```
d = round(2^shift / 乘數)
```

位移量要算總和。`shr 0x23` 就是 35；如果用 `mul` 取 `rdx`（高 64 位元），等於先位移 64。

近似值不代表精確，所以工具要檢查誤差夠不夠小：

```python
"""從乘數與位移反推除數，並確認對所有 32 位元輸入都成立。"""
import sys

def recover(m, shift):
    """floor(x * m / 2**shift) 是不是 floor(x / d)？回傳 d 或 None。"""
    d = round(2**shift / m)
    if d < 2:
        return None
    err = m * d - 2**shift              # 乘數比真正的倒數大了多少（乘上 d）
    # x 的誤差是 x*err/(d*2^shift)，必須小於 1/d，才不會多進一位
    return d if 0 <= err and (2**32 - 1) * err < 2**shift else None

if __name__ == "__main__":
    m, shift = int(sys.argv[1], 0), int(sys.argv[2], 0)
    d = recover(m, shift)
    print(f"m={m:#x} shift={shift} → " + (f"無號 32 位元除以 {d}" if d else "不是精確的無號除法"))
    if d:                               # 邊界最容易錯：倍數的前後
        xs = [k * d + r for k in (0, 1, 2**32 // d - 1, 2**32 // d) for r in (-1, 0, 1)]
        assert all((x * m) >> shift == x // d for x in xs if 0 <= x < 2**32)
```

```
$ python3 magic.py 0xcccccccd 35
m=0xcccccccd shift=35 → 無號 32 位元除以 10
$ python3 magic.py 0x24924924a0000000 64
m=0x24924924a0000000 shift=64 → 無號 32 位元除以 7
$ python3 magic.py 0x24924925 32
m=0x24924925 shift=32 → 不是精確的無號除法
```

最後一個例子為什麼失敗？它是 gcc 的 `x / 7`，需要額外的修正步驟。

### 同一個除法，兩種長相

除以 7 的精確乘數需要 33 位元，放不進 32 位元暫存器。兩個編譯器的處理不同：

```
gcc 11                              clang 23
  mov   eax,edi                       mov     eax, edi
  imul  rax,rax,0x24924925            movabs  rcx, 0x24924924a0000000
  shr   rax,0x20                      mul     rcx
  sub   edi,eax                       mov     rax, rdx
  shr   edi,1                         ret
  add   eax,edi
  shr   eax,0x2
  ret
```

左邊是教科書上的經典序列：用 32 位元算，再以「減、右移、加、右移」補回第 33 位元。右邊把 33 位元的乘數預先左移，用 64 位元乘法取高半部。

舊文章多半只寫左邊。**慣用法會隨編譯器版本改變**，這也表示它能反過來透露編譯器的身分。

### 有號、取餘數、整除判斷

| 組語特徵 | 還原 | 說明 |
|---|---|---|
| `imul 0x66666667`，`shr 63` 與 `sar 0x22` 的結果相加 | `(int)x / 10` | 加上符號位元，讓負數向 0 取整 |
| `lea [rdi+7]; test; cmovns; sar 3` | `(int)x / 8` | 負數先加 7 再右移；若沒有修正，就是 `x >> 3` |
| 除法序列後接 `add edx,edx; lea [rdx+4*rdx]; sub` | `x % 10` | `x - (x/10)*10`，乘 10 拆成乘 2 再乘 5 |
| `imul 0xaaaaaaab; cmp 0x55555556; setb` | `x % 3 == 0` | 沒有位移！乘數是 3 的模反元素 |
| `lea [rdi+8*rdi]; lea [rax+4*rax]` | `x * 45` | 9 × 5 |

第四列最容易誤認。`0xaaaaaaab` 同時是「除以 3」的乘數（配合位移 33）與 3 在模 2^32 下的**反元素**。分辨方法是看後面接什麼：

- 接**右移**：除法。
- 接**比較**：整除判斷。3 的倍數乘上反元素後，剛好落在 0 到 `0x55555555`；其他數落在外面。

## 二、比較：兩個條件合成一個

```
<is_digit>:
    add   edi, -0x30
    xor   eax, eax
    cmp   edi, 0xa
    setb  al              # 無號比較
```

原始碼是 `c >= '0' && c <= '9'`。減去下界後做**無號**比較，小於下界的值會繞回成很大的數，一次比較就涵蓋兩邊。

看到「減常數，再用 `setb`/`jae`/`ja`」就讀成範圍檢查：`下界 <= x < 下界 + 寬度`。`0x30` 是 `'0'`，很多常數查一下 ASCII 就有答案。

### 位元遮罩代替一串 ==

`is_vowel` 更進一步：

```
    lea   ecx, [rdi - 0x61]     # c - 'a'
    cmp   cl, 0xf               # 超過 'o' 就離開
    jae   ...
    mov   edx, 0x4111
    bt    edx, ecx              # 測試第 (c-'a') 個位元
    ...
    cmp   dil, 0x75             # 'u' 太遠，單獨比較
```

把 `0x4111` 展開成位元：第 0、4、8、14 位是 1，加上 `'a'` 就是 a、e、i、o。整個集合塞進一個常數。看到 `bt` 配一個怪常數，就把它展開成集合。

## 三、控制流

### Tail call

```
<emit_long>:
    lea  rsi, [rdi + 0x1]
    mov  edi, 0x2
    jmp  ...                      # R_X86_64_PLT32  emit-0x4
```

函式結尾不是 `ret`，而是跳到**另一個函式的開頭**。這是 `return emit(2, v + 1);`。

工具很容易在這裡犯錯：把 `jmp` 當成函式內跳躍，將兩個函式黏在一起。判斷方法是看堆疊。`jmp` 之前堆疊已經恢復成進入時的樣子，參數暫存器也擺好了，就是 tail call。

它對除錯也有影響：`emit_long` 不會出現在 backtrace 裡，因為它的 frame 已經不存在。

### 遞迴不見了

`gcd` 的原始碼是遞迴，組語裡沒有任何 `call`，只有往回跳的迴圈。尾遞迴消除後，**無法分辨**作者寫的是遞迴還是 `while`。還原成迴圈就好。

同一個函式裡還有這段，原始碼完全沒有對應：

```
    mov   rdx, rax
    or    rdx, rcx
    shr   rdx, 0x20       # 兩個數的高 32 位元都是 0 嗎？
    jne   ...             # 不是 → 64 位元 div
    div   ecx             # 是   → 32 位元 div，在部分 CPU 上快很多
```

這是編譯器加入的捷徑。**兩條路徑算同一件事，只差運算寬度**時，還原時合併成一個 `%`。

### Switch：jump table 與查表

```
<op_cost>:
    cmp     edi, 0x6
    ja      ...                      # 超過 6 → default
    mov     ecx, edi
    lea     rdx, [rip]               # R_X86_64_PC32  .rodata-0x4
    movsxd  rcx, dword ptr [rdx + 4*rcx]
    add     rcx, rdx
    jmp     rcx
```

這是 **jump table** 的典型形狀：上界檢查、取表、相加、間接跳躍。表裡存的是 32 位元**相對位移**，這樣 position-independent 的程式不需要執行期重定位。

`cmp edi, 0x6` 告訴你表有 7 格。用 `llvm-readelf -r` 看每一格指到哪裡：

```
0000000000000000  ...  R_X86_64_PC32  ...  .text + 1dd     ← case 0
0000000000000004  ...  R_X86_64_PC32  ...  .text + 216     ← case 1
...
0000000000000014  ...  R_X86_64_PC32  ...  .text + 224     ← case 5
0000000000000018  ...  R_X86_64_PC32  ...  .text + 216     ← case 6
```

這些數字不能直接當成目標。每格的 relocation 是相對於**那一格自己的位址**，要扣掉格子的位移 `4*i`：

| case | addend | 扣掉 4i | 目標的內容 |
|---|---|---|---|
| 0 | 0x1dd | 0x1dd | `emit(0, 10)`，而且是 tail call |
| 1 | 0x216 | 0x212 | `emit(1, 11) + 1` |
| 5 | 0x224 | **0x210** | 直接返回 -1 |
| 6 | 0x216 | **0x1fe** | `emit(8, 15) \| 4` |

case 1 和 case 6 的 addend 相同，目標卻不同。case 5 指向 default，代表原始碼**沒有寫** case 5。已經連結好的執行檔沒有這些 relocation，要自己讀表算：`目標 = 表的起點 + 表[i]`。

`days` 也是 switch，但沒有任何跳躍：

```
<days>:
    dec    edi
    xor    eax, eax
    cmp    edi, 0xb
    ja     ...                            # 不在 1~12 → 回傳 0
    lea    rcx, [rip]                     # .rodata+0x18
    movzx  eax, byte ptr [rax + rcx]
```

每個 case 都只回傳常數時，編譯器改成查表。`.rodata` 裡的內容是 `1f 1c 1f 1e 1f 1e 1f 1f 1e 1f 1e 1f`，換成十進位是 31、28、31、30……十二個月的天數。**資料常常比程式碼更快說出答案**。

## 四、迴圈：先找出哪一段才是本體

`sum` 的原始碼只有一行迴圈，組語有五段：

```
 ┌─ 檢查 n == 0 ────────────> 回傳 0
 ├─ 檢查 n < 8 ─────────────> 跳到純量尾端
 │
 ├─ 向量本體：每次處理 8 個元素
 │     movdqu xmm2, [rdi + 4*rax]
 │     paddd  xmm1, xmm2                 ← 累加器 1
 │     movdqu xmm2, [rdi + 4*rax + 0x10]
 │     paddd  xmm0, xmm2                 ← 累加器 2
 │     add    rax, 0x8
 │
 ├─ 水平加總：把 4 格加成 1 個數
 │     paddd / pshufd 0xee / paddd / pshufd 0x55 / paddd / movd
 │
 └─ 純量尾端：處理剩下的 0~7 個
       add  eax, dword ptr [rdi + 4*rcx]    ← 原始迴圈長這樣
       inc  rcx
       cmp  rsi, rcx
```

讀法是**先看純量尾端**。它就是原本的迴圈，一次一個元素，最好懂。再確認向量本體做同樣的事，然後忽略其餘部分。

元素型別看指令：`paddd` 是 32 位元整數，`paddq` 是 64 位元，`addps` 是單精度浮點。`and rcx, -0x8` 透露一次處理 8 個。

用 AVX-512 或某些設定時，尾端可能改用遮罩處理，就沒有純量迴圈可看（[Ch 15](./15-loop-vectorization-vplan.md)）。gcc 11 的 `-O2` 則不做向量化，同一個函式迴圈本體只有 4 條指令。

### 展開

`fnv` 的本體裡，同樣的三條指令出現四次，只有位移不同：

```
    movzx  edx, byte ptr [rdi]
    xor    edx, eax
    imul   eax, edx, 0x1000193
    movzx  edx, byte ptr [rdi + 0x1]
    xor    edx, eax
    imul   eax, edx, 0x1000193
    ...
```

這是展開 4 次。後面的餘數迴圈（`and ecx, 0x3` 算出次數）又是原始形狀。

這裡還有更快的捷徑：拿 `0x811c9dc5` 與 `0x1000193` 去查，就知道是 FNV-1a 雜湊。雜湊、加密、壓縮演算法都有**標誌性常數**。看到不認得的 32 位元常數，先搜尋再分析。

## 五、函式邊界：會消失，也會憑空出現

### Inlining

`fold` 是 `static` 函式，在 `fnv` 裡完全展開，binary 中找不到它。沒有符號時，線索是**同一段指令形狀出現在很多地方**。還原時替它取一個名字，程式會好讀很多。

有除錯資訊時，inlining 是有紀錄的：

```
$ clang -O2 -g -c puzzle.c -o pd.o
$ llvm-symbolizer -e pd.o -i 0x113
fold
.../puzzle.c:20:57
fnv
.../puzzle.c:23:21
```

同一個位址回報兩層。`-i` 會印出整條 inline 鏈。

### Outlining

反方向也存在。`-Oz` 之類以大小為重的設定，會把重複片段抽成新函式：

```c
#include <stdio.h>
#include <stdlib.h>

__attribute__((cold, noreturn)) void die(const char *why, int a, int b);

int parse(const int *p, int n) {
    int acc = 0;
    for (int i = 0; i < n; i++) {
        if (__builtin_expect(p[i] < 0, 0)) {
            fprintf(stderr, "bad value %d at %d\n", p[i], i);
            fprintf(stderr, "sum so far %d\n", acc);
            die("negative", i, p[i]);
        }
        acc = acc * 3 + p[i];
    }
    return acc;
}

/* 三段一樣的程式碼，-Oz 下的 machine outliner 會抽出來 */
extern volatile int port[8];
void init_a(void) { port[0] = 1; port[1] = 2; port[2] = 3; port[3] = 4; port[5] = 9; }
void init_b(void) { port[0] = 1; port[1] = 2; port[2] = 3; port[3] = 4; port[6] = 7; }
void init_c(void) { port[0] = 1; port[1] = 2; port[2] = 3; port[3] = 4; port[7] = 5; }
```

```
$ clang -Oz -mllvm -enable-machine-outliner=always -c cold.c
<init_a>:
    mov   rax, qword ptr [rip]              # port 的位址
    call  <OUTLINED_FUNCTION_0>
    mov   dword ptr [rax + 0x14], 0x9
    ret
<OUTLINED_FUNCTION_0>:
    mov   dword ptr [rax], 0x1
    mov   dword ptr [rax + 0x4], 0x2
    mov   dword ptr [rax + 0x8], 0x3
    mov   dword ptr [rax + 0xc], 0x4
    ret
```

`OUTLINED_FUNCTION_0` 不是作者寫的函式。去掉符號後，辨認它的線索是**不遵守呼叫慣例**：參數放在 `rax`，正常的 System V 函式第一個整數參數在 `rdi`。反編譯器常在這裡給出錯誤的參數列表。還原時把內容貼回呼叫處。

### 冷路徑

同一個檔案裡，`parse` 的錯誤處理被移到 `ret` **之後**：

```
<parse>:
    ...
    js    0x3f            # 負數 → 跳到很後面
    ...
    ret
    mov   r12, ...        # 0x3f：印錯誤訊息，最後呼叫 die
    ...
    call  ...             # die；後面沒有任何指令
```

兩個線索：

- **正常路徑不跳躍**，往後跳的多半是錯誤處理。先讀不跳的那條，可以最快掌握主要功能。
- `call` 之後沒有指令，下一個位元組就是別的函式。代表被呼叫者不會返回（`noreturn`）。工具若不知道這點，會把下一個函式誤接上來。

## 實戰：從零還原一個函式

下面是沒有符號資訊的函式。先花 10 分鐘自己試，再往下看。

```
   0:  test    rdi, rdi
   3:  je      0x73
   5:  xor     ecx, ecx
   7:  movabs  rsi, -0x3333333333333333
  11:  xor     r8d, r8d
  20:  mov     rax, rdi
  23:  mul     rsi
  26:  shr     rdx, 0x3
  2a:  lea     rax, [rdx + rdx]
  2e:  lea     rax, [rax + 4*rax]
  32:  mov     r9, rdi
  35:  sub     r9, rax
  38:  lea     eax, [r9 + r9]
  3c:  cmp     r9, 0x5
  40:  lea     r10d, [r9 + r9 - 0x9]
  45:  cmovb   r10d, eax
  49:  test    ecx, ecx
  4b:  cmove   r10d, r9d
  4f:  add     r8d, r10d
  52:  xor     ecx, 0x1
  55:  cmp     rdi, 0x9
  59:  mov     rdi, rdx
  5c:  ja      0x20
  5e:  imul    ecx, r8d, 0xcccccccd
  65:  ror     ecx
  67:  xor     eax, eax
  69:  cmp     ecx, 0x1999999a
  6f:  setb    al
  72:  ret
  73:  mov     eax, 0x1
  78:  ret
```

**第一步，畫出骨架。** 0x5c 往回跳到 0x20，所以 0x20 到 0x5c 是迴圈。前面是初始化，後面是收尾。輸入是 0 時直接回傳 1。

**第二步，認慣用法。**

| 位址 | 慣用法 | 還原 |
|---|---|---|
| 20–26 | 乘 `0xcccccccccccccccd`，取高半部，再右移 3（共 67） | `q = x / 10` |
| 2a–35 | `x - q*10` | `d = x % 10` |
| 59, 55 | `x` 換成 `q`；原本的 `x > 9` 就繼續 | `x /= 10; while (x)` |
| 52 | 每圈 `ecx` 在 0、1 之間切換 | `odd = !odd` |
| 5e–6f | 乘反元素、旋轉、比較 | `sum % 10 == 0` |

最後一列是整除判斷的偶數版本：10 = 2 × 5，乘 5 的反元素，再用 `ror` 確認最低位是 0。

**第三步，處理剩下的。** 0x38 到 0x4b 有兩個 `cmov`：

- `d < 5` 時取 `2d`，否則取 `2d - 9`。
- `odd == 0` 時改取 `d`。

**第四步，問它在做什麼。** 從右邊逐位處理十進位數字，每隔一位乘 2，超過 9 就減 9，總和能被 10 整除。這是 **Luhn 檢查碼**，用在信用卡號上。

```c
#include <stdint.h>
static uint32_t weight(uint32_t d, int odd) {
    if (!odd) return d;
    d *= 2;
    return d > 9 ? d - 9 : d;
}
int mystery(uint64_t card) {
    uint32_t sum = 0;
    int odd = 0;
    while (card) {
        sum += weight(card % 10, odd);
        card /= 10;
        odd = !odd;
    }
    return sum % 10 == 0;
}
```

原始碼把 `2d > 9` 寫在前面，編譯器改寫成 `d < 5`。`weight` 被 inline，兩個分支都變成 `cmov`。

**第五步，驗證。** 用相同編譯器重新編譯你的還原結果，和原始組語比對。長得不同沒有關係，但差異要能解釋。更可靠的是差分測試：對同一批輸入執行兩者，或用 [Ch 36](./36-translation-validation.md) 的方法證明等價。

## 對比與取捨

| 方法 | 適合 | 不適合 |
|---|---|---|
| 逐條翻譯 | 很短的片段、手寫組語 | 任何開過最佳化的程式 |
| 辨認慣用法 | 編譯器產生的程式碼 | 混淆過的程式 |
| 反編譯器 | 大範圍瀏覽、找出重點函式 | 當作最終答案；outlining、noreturn、jump table 常出錯 |
| 動態追蹤 | 間接跳躍、複雜資料流 | 沒被執行到的路徑 |

為什麼有了反編譯器還要會讀組語？反編譯器輸出的 C 看起來很有說服力，錯的時候也一樣。能回頭檢查組語，你才知道該相信哪一部分。

## 踩雷集錦

1. **「乘以大常數，一定是加密或雜湊」**：先檢查是不是除法。用 `magic.py` 算一次只要幾秒。
2. **「`0xaaaaaaab` 就是除以 3」**：後面若接比較而不是右移，它是整除判斷。
3. **「`jmp` 一定留在同一個函式裡」**：可能是 tail call。
4. **「magic number 對應唯一的除數」**：還要看位移量，以及輸入的範圍。編譯器若知道範圍較小，會用較短的乘數（練習 1 會遇到）。
5. **「這個函式的參數在 `rax`，是特殊呼叫慣例」**：多半是 outlining。
6. **「還原結果重新編譯後不一樣，所以錯了」**：編譯器版本與旗標都會造成差異。看語意，不看位元組。

## 進階：猜出編譯器與旗標

知道編譯器，就知道該預期哪些慣用法。線索包括：

- `.comment` section：`llvm-readelf -p .comment 檔案`，沒有被 strip 時會直接寫版本。
- 函式開頭的 `endbr64`：啟用了 CET。Ubuntu 的 gcc 預設開啟。
- 除以 7 的形狀：如前面所見。
- 陣列加總有沒有向量化：gcc 11 的 `-O2` 不做，clang 會做。

單一線索不可靠，幾個合起來才有把握。

## 動手練習

還原下面兩個函式。寫成 C 後，用 `clang -O2` 編譯，和這裡的組語比對。

```
<f>:
    mov   eax, edi
    mov   ecx, 0x91a2b3c5
    imul  rcx, rax
    shr   rcx, 0x2b
    imul  eax, ecx, 0xe10
    sub   edi, eax
    imul  edx, edi, 0x889
    shr   edx, 0x11
    imul  eax, ecx, 0x64
    add   eax, edx
    ret

<g>:
    cmp     edi, 0x20
    ja      L
    mov     eax, 0x1
    mov     ecx, edi
    movabs  rdx, 0x100000600
    bt      rdx, rcx
    jae     L
    ret
L:  xor     eax, eax
    cmp     edi, 0xd
    sete    al
    ret
```

<details>
<summary>答案</summary>

```c
#include <stdint.h>
uint32_t f(uint32_t s) {
    uint32_t h = s / 3600;
    uint32_t m = s % 3600 / 60;
    return h * 100 + m;
}
int g(unsigned c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r';
}
```

`f` 把秒數轉成 HHMM 形式的整數。第一個除法用 `magic.py 0x91a2b3c5 43` 可以得到 3600。第二個 `0x889 >> 17` 約等於除以 60，但 `magic.py` 會說它**不精確**。原因是被除數是 `s % 3600`，最大 3599。編譯器靠範圍分析（[Ch 33](./33-range-analysis-bce.md)）知道這件事，所以敢用只在小範圍內正確的乘數。

`g` 判斷空白字元。`0x100000600` 的第 9、10、32 位是 1，也就是 tab、換行、空格；`0xd` 是 `\r`，被單獨比較。

</details>

## 本章重點整理

- 不要逐條翻譯。認出改寫的模式，再用數學或重新編譯驗證。
- 大常數接位移是除法，接比較是整除判斷，接 `bt` 是集合。
- 向量化的迴圈先讀純量尾端；`switch` 先讀表；未知常數先搜尋。
- 函式邊界不可靠：inlining 讓它消失，tail call 讓它模糊，outlining 讓它憑空出現。

## 自我檢核

- [ ] 不看筆記，說明 `imul 0xaaaaaaab` 的兩種意義，以及如何分辨。
- [ ] 為什麼 `x / 8`（有號）需要三、四條指令，`x >> 3` 只要一條？
- [ ] 給你一個 jump table 的 `.rodata` 傾印，你會用什麼步驟算出每個 case 的目標？
- [ ] 看到一個用 `rax` 傳參數的小函式，列出你會檢查的事。
- [ ] 有哪些原始碼資訊是無論如何都還原不了的？

## 延伸閱讀

### 論文

- **[Division by Invariant Integers using Multiplication](https://gmplib.org/~tege/divcnst-pldi94.pdf)** — Granlund、Montgomery，PLDI（1994）
  - **核心貢獻**：給出乘數與位移的選法，並證明對所有輸入精確。GCC 的實作源自這篇。
  - **讀哪裡**：無號除法那節看懂定理與圖中的程式；有號與整除判斷各有一節，對照本章的表格。
  - **前提**：會模運算。

### 工具與文件

- **[libdivide](https://libdivide.com/)** — 執行期版本的同一套技巧
  - **為什麼值得讀**：除數到執行期才知道、但會重複使用時，也能套用這個方法。讀原始碼可以看到 33 位元乘數的處理。
- **[llvm-objdump](https://llvm.org/docs/CommandGuide/llvm-objdump.html)** — LLVM 官方手冊
  - **讀哪裡**：`--disassemble-symbols`、`--reloc`、`--source` 三個選項。
  - **前提**：無。

第五部分到此結束。你看過編譯器怎麼出錯、怎麼被測試、怎麼被證明，也看過正確的最佳化如何影響安全。接下來用一個練習把這些串起來。

→ [練習 E — 在埋錯的 optimizer 裡找出 miscompile](./practice-e-find-miscompile.md)
