# Ch 8 — UB、poison 與 freeze

> **目標**：說得出編譯器為什麼可以刪掉你的檢查，看得懂 IR 裡的 `nsw`、`poison`、`undef`、`freeze`，並能用工具抓出這類問題。

> **環境**：LLVM/clang 23.1.8、gcc 11.4，Linux x86-64。`undef` 的定位一直在調整，本章以 23.1 的 LangRef 為準。

## 為什麼需要這個？

這個函式檢查加法有沒有溢位：

```c
int grows(int x) { return x + 1 > x; }
```

放進 `x = INT_MAX`（有號 32 位元整數的最大值 2147483647）執行：

```
$ clang -O0 ovf.c -o ovf && ./ovf
signed:   0
unsigned: 0
$ clang -O2 ovf.c -o ovf && ./ovf
signed:   1
unsigned: 0
$ clang -O2 -fwrapv ovf.c -o ovf && ./ovf
signed:   0
unsigned: 0
```

同一份原始碼，`-O0` 回答 0，`-O2` 回答 1。無號版本則一直是 0。這不是編譯器的 bug。C 標準規定有號整數溢位是**未定義行為（undefined behavior, UB）**：標準對這種程式的行為沒有任何要求。

為什麼要留下這種洞？C 語言剛標準化時，各家硬體對溢位、過大的位移量、非法位址的處理都不一樣。指定任何一種，都會讓其他機器多付成本。後來最佳化器發現，UB 還可以當作**事實的來源**：「合法的程式不會這樣做，所以我可以假設它不發生」。

這一章的問題是：編譯器怎麼使用這個假設，又怎麼避免自己被它反噬。

## 先建立直覺：考卷上的「題目保證」

數學題常寫「已知 x 是正整數」。解題時你會直接約掉 `x`，不會討論 `x = 0`。如果出題的人其實給了 0，你的答案錯了，但推導沒有錯。

C 的 UB 就是這種「題目保證」：

```
程式設計師寫：            編譯器讀到：
  x + 1（有號）    ──>    「保證不溢位」
  *p              ──>    「保證 p 可以解參考」
  a[i]            ──>    「保證 i 沒有越界」
  1 << n          ──>    「保證 0 ≤ n < 32」
```

編譯器沒有惡意，也不會特地偵測 UB 再搗亂。它只是拿這些保證去推導，前提不成立時，結論就變得奇怪。

這個比喻的限制：考試時你看得到題目保證。寫 C 的時候，保證是隱含的，而且會往回影響前面的程式碼。

## UB 讓哪些最佳化成立？

### 有號溢位

clang 把 `grows` 翻譯成：

```llvm
define dso_local i32 @grows(i32 noundef %x) #0 {
entry:
  %add = add nsw i32 %x, 1
  %cmp = icmp sgt i32 %add, %x
  %conv = zext i1 %cmp to i32
  ret i32 %conv
}
```

`nsw`（no signed wrap）就是「保證有號不溢位」。有了它，`x + 1 > x` 恆真，函式變成 `return 1`。無號的 `add` 沒有 `nsw`，因為標準規定無號數會回繞，所以必須保留比較：

```asm
grows_u:
	xor	eax, eax
	cmp	edi, -1
	setne	al
	ret
```

這個假設的價值，在索引計算上看得最清楚：

```c
long sum(const int *a, int from, int n) {
    long s = 0;
    for (int i = from; i < n; i++)
        s += a[i * 2];
    return s;
}
```

`-O1` 的迴圈本體，左邊是預設，右邊加上 `-fwrapv`（規定有號數要回繞）：

```asm
; 預設                                 ; -fwrapv
.L:                                    .L:
  movsxd rsi, dword ptr [rdi + 8*rcx]    movsxd rsi, esi
  add    rax, rsi                        movsxd rdx, dword ptr [rdi + 4*rsi]
  inc    rcx                             add    rax, rdx
  cmp    rdx, rcx                        add    esi, 2
  jne    .L                              dec    rcx
                                         jne    .L
```

`i * 2` 若可能回繞，每圈都得先算 32 位元的結果，再符號擴展成 64 位元位址。保證不溢位時，整個索引可以直接用 64 位元計數器。（標籤名稱整理過，指令照貼。）

### 解參考過的指標不是 null

```c
struct tun { int flags; int id; };

int poll_flags(struct tun *t, int *seen) {
    *seen = t->flags;
    if (!t)
        return -1;
    return t->id;
}
```

`*t` 已經讀過了。如果 `t` 是 null，那行就是 UB；所以走到 `if` 時，`t` 必定不是 null，檢查是多餘的：

```asm
poll_flags:
	mov	eax, dword ptr [rdi]
	mov	dword ptr [rsi], eax
	mov	eax, dword ptr [rdi + 4]
	ret
```

檢查和 `-1` 都消失了。加上 `-fno-delete-null-pointer-checks` 後，`test rdi, rdi` 會回來。

這不是假想情境。2009 年 Linux 核心的 TUN 驅動程式有這樣的結構（CVE-2009-1897）：先從 `tun` 讀出 `sk`，再檢查 `tun` 是不是 null。原始碼看起來有檢查，GCC 把它刪掉了。在一般程式裡，null 解參考會直接當掉；但當時的攻擊者有辦法把記憶體映射到位址 0，於是第一次讀取成功，後面也沒有檢查攔住它。核心後來以 `-fno-delete-null-pointer-checks` 編譯。

把那個結構縮小，用今天的編譯器試：

```c
struct sock { int id; };
struct tun  { int flags; struct sock *sk; };

int poll(struct tun *t) {
    struct sock *sk = t->sk;
    if (!t)
        return -1;
    return sk->id;
}
```

```asm
; gcc 11 -O2                    ; clang 23 -O2
poll:                           poll:
  mov rax, QWORD PTR 8[rdi]       test rdi, rdi
  mov eax, DWORD PTR [rax]        je   .LBB0_1
  ret                             mov  rax, qword ptr [rdi + 8]
                                  mov  eax, dword ptr [rax]
                                  ret
                                .LBB0_1:
                                  mov  eax, -1
                                  ret
```

（省略 gcc 的 `endbr64`。）gcc 刪掉檢查，clang 卻保留了。原因是 `sk` 只在檢查之後才用到，InstCombine 先把 load 往下搬到用到它的分支，解參考就不再發生於檢查之前。

教訓是：**UB 的後果取決於 pass 的順序，不是一條固定的規則**。「我的編譯器沒有刪」不能當作安全的證據。

## 底層機制：兩種等級的 UB

### 為什麼需要延遲的 UB？

假設「溢位的當下」就是 UB。考慮：

```llvm
define i32 @spec(i1 %c, i32 %x) {
entry:
  br i1 %c, label %t, label %j
t:
  %y = add nsw i32 %x, 1
  br label %j
j:
  %r = phi i32 [ %y, %t ], [ 0, %entry ]
  ret i32 %r
}
```

編譯器想把 `%y` 提到分支前面無條件計算，這樣就不需要跳躍。但如果 `%c` 是假、而 `%x` 恰好是 `INT_MAX`，原本的程式沒有溢位，改寫後卻有了。改寫會**憑空製造 UB**，所以不合法。

除法確實就是這樣。對照兩個函式經過 `simplifycfg,instcombine` 的結果：

```llvm
define i32 @spec(i1 %c, i32 %x) {
entry:
  %y = add nsw i32 %x, 1
  %spec.select = select i1 %c, i32 %y, i32 0
  ret i32 %spec.select
}

define i32 @spec_div(i1 %c, i32 %x) {
entry:
  br i1 %c, label %t, label %j

t:                                                ; preds = %entry
  %y = udiv i32 100, %x
  br label %j

j:                                                ; preds = %t, %entry
  %r = phi i32 [ %y, %t ], [ 0, %entry ]
  ret i32 %r
}
```

加法提前了，`udiv` 沒動，因為除以零是**立即 UB（immediate UB）**，一執行程式就失去意義。

LLVM 的辦法是讓溢位成為**延遲 UB（deferred UB）**：`add nsw` 溢位時不出事，只產生一個特殊值 **poison**。只要沒有人真正依賴它，就沒有問題。上面的 `select` 沒選到 `%y` 時，poison 被丟掉，結果仍是 0。

### poison 的傳播規則

poison 像 Excel 的 `#N/A`，碰到誰就感染誰：

- 多數指令只要有一個運算元是 poison，結果就是 poison，連 `and i32 poison, 0` 也是。
- `select` 例外：只看條件與被選中的那一邊。`phi` 也只看實際走來的那一邊。
- 用在某些地方會升級成立即 UB：`br` 的條件、load/store 的位址、除數、標了 `noundef` 的參數與回傳值。

LLVM 23 附了一個會追蹤這些規則的直譯器 `llubi`（UB-aware interpreter）。`lli` 執行 IR 時只管算出結果，`llubi` 則會在 UB 發生的地方停下來。寫一個會溢位的程式：

```llvm
define i32 @main() {
  %max = add i32 2147483646, 1
  %p = add nsw i32 %max, 1
  %dead = mul i32 %p, 3
  %sel = select i1 true, i32 42, i32 %p
  %cmp = icmp sgt i32 %p, 0
  br i1 %cmp, label %a, label %b
a:
  ret i32 0
b:
  ret i32 1
}
```

```
$ llubi --verbose poison_run.ll
Entering function: main
  %max = add i32 2147483646, 1 => i32 2147483647
  %p = add nsw i32 %max, 1 => poison
  %dead = mul i32 %p, 3 => poison
  %sel = select i1 true, i32 42, i32 %p => i32 42
  %cmp = icmp sgt i32 %p, 0 => poison
Stacktrace:
#0   br i1 %cmp, label %a, label %b at @main poison_run.ll:7
Immediate UB detected: Branch on poison condition.
error: Execution of function 'main' failed.
```

`%p`、`%dead`、`%cmp` 都是 poison，程式照樣往下走。`%sel` 沒選它，得到正常的 42。直到 `br` 依賴它，才變成立即 UB。

> 這也解釋了 [Ch 6](./06-scalar-optimizations.md) 的疑問：GVN 為什麼可以在 `x == 42` 的分支裡把 `x` 換成 42？因為 `br` 的條件若是 poison 就已經是 UB 了，走進分支代表條件是真實的比較結果。

### undef：每次看都不一樣的值

**undef** 是較早出現的設計，代表「任意位元」。它最反直覺的地方是：**每一次使用都可以是不同的值**。

```llvm
define i1 @self() {
  %r = icmp eq i32 undef, undef
  ret i1 %r
}

define i32 @twice_undef() {
  %u = add i32 undef, 0
  %r = add i32 %u, %u
  ret i32 %r
}
```

經過 `opt -passes=instsimplify`：

```llvm
define i1 @self() {
  ret i1 undef
}

define i32 @twice_undef() {
  ret i32 undef
}
```

自己不一定等於自己，`u + u` 也不保證是偶數。這種語意會傷害完全無關的程式碼。例如 `x * 2` 改成 `x + x` 看似等價，但前者一定是偶數，後者在 `x` 是 undef 時不是。LLVM 沒辦法排除 `x` 是 undef，就不能做這個改寫。

poison 沒有這個麻煩，它只有「有毒」一種狀態，因此更容易推理。兩者的差別：

| | undef | poison |
|---|---|---|
| 意思 | 任意值，每次使用可以不同 | 一個錯誤運算的結果 |
| `and x, 0` | 0 | poison |
| `br` 用它當條件 | 立即 UB | 立即 UB |
| 可以換成任意具體值嗎？ | 可以 | 可以，也可以換成 undef |
| 23.x 的定位 | 已棄用，只留給讀取未初始化記憶體 | 主力 |

LLVM 23 的 UB 手冊把它們排成一條線，**只能由左往右替換**：

```
立即 UB  >  poison  >  undef  >  freeze(poison)  >  具體的值
```

往右走是縮小可能性，永遠安全。往左走等於替程式增加新的壞行為。

### undef 現在還剩什麼？

LangRef 23.1 明確要求「只要可能，就用 poison 取代 undef」。UB 手冊則寫道，undef 已棄用，唯一尚未被取代的用途是**讀取未初始化的記憶體**。所以 C 的未初始化變數，經過 mem2reg 仍會變成 undef：

```c
#include <stdio.h>
int main(void) { int x; if (x == x) puts("equal"); else puts("not equal"); }
```

```
$ clang -O0 same.c -o same && ./same
equal
$ clang -O2 same.c -o same && ./same
```

`-O2` 的版本兩句都沒有印。`x == x` 是 undef，拿它當 `br` 條件是立即 UB，整條路徑被視為不會發生。

為什麼最後一塊這麼難換？一個 `load i32` 可能讀到「一半有初始化、一半沒有」的資料，例如 bit-field。改成 poison 的話，一個壞位元會毒掉整個值。23.1 的 LangRef 已列入 **byte type**（寫成 `b32`），可以逐位元記錄哪些部分有毒，文件列出的用途就包含可能未初始化的資料。這個領域仍在變動，讀舊文章時請核對版本。

## freeze：把不確定的值定下來

有些改寫需要在 `br` 用到一個可能有毒的值。以**迴圈外提條件（loop unswitching）** 為例。迴圈裡有個不變的條件 `%c`，把它移到外面，每圈就不必再判斷：

```llvm
define void @f(i32 %n, i1 %c) {
entry:
  br label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %i2, %latch ]
  %go = icmp ult i32 %i, %n
  br i1 %go, label %body, label %exit
body:
  br i1 %c, label %then, label %else
then:
  call void @a()
  br label %latch
else:
  call void @b()
  br label %latch
latch:
  %i2 = add i32 %i, 1
  br label %loop
exit:
  ret void
}
```

陷阱在 `n = 0`：原本迴圈一圈都沒跑，根本沒有對 `%c` 做分支。移到外面後，一定會做。如果 `%c` 是 poison，就憑空製造了立即 UB。

看 LLVM 怎麼處理：

```
$ opt -passes='loop(simple-loop-unswitch<nontrivial>)' -S unswitch.ll
...
entry:
  %c.fr = freeze i1 %c
  br i1 %c.fr, label %entry.split.us, label %entry.split
...
```

**`freeze`** 的規則是：輸入正常就原樣通過；輸入是 undef 或 poison，就挑一個任意但**固定**的值。之後所有使用者看到的都相同，拿來分支是安全的。走錯邊也無妨，因為迴圈根本不會執行。

我們可以證明它不是裝飾。呼叫 `f(0, poison)`，分別執行原始版本、LLVM 的版本，以及手動把 freeze 換成 `add i1 %c, false`（等於沒有作用）的版本：

```
$ llubi m_unswitch.ll; echo $?      # 原始版本
0
$ llubi m_sw.ll; echo $?            # LLVM 產生的版本
0
$ llubi m_sw_bad.ll; echo $?        # 拿掉 freeze
Stacktrace:
#0   br i1 %c.fr, label %entry.split.us, label %entry.split at @f m_sw_bad.ll:15
#1   call void @f(i32 0, i1 poison) at @main m_sw_bad.ll:65
Immediate UB detected: Branch on poison condition.
error: Execution of function 'main' failed.
1
```

freeze 的代價是擋住後續推理。`freeze(x)` 不再保留「x 是 poison 就是 UB」的資訊，也會切斷模式比對。所以能證明不需要時就不放：把參數改成 `i1 noundef %c`，同一個 pass 就直接用 `%c`。clang 會替一般的 C 參數標上 `noundef`，因此你在 C 產生的 IR 裡比較少看到 freeze。

## 對比與取捨

| 語言或設定 | 有號溢位 | 得到 | 付出 |
|---|---|---|---|
| C/C++ 預設 | UB | 索引與迴圈推理 | 錯誤可能無聲放大 |
| `-fwrapv` | 回繞 | 可預測 | 失去部分迴圈最佳化 |
| `-fsanitize=signed-integer-overflow` | 報告 | 找得到 bug | 每次運算多一個檢查 |
| Rust debug / release | panic / 回繞（預設設定） | 語言層級的定義 | 編譯器需要另外證明不溢位 |

IR 層級也有取捨。把所有錯誤都定成立即 UB，前端能表達最強的保證，但什麼都不能提前計算。全部定成具體的值，語意最乾淨，卻讓最佳化器失去資訊。poison 加 freeze 是中間點：預設保留資訊，需要時才付費切斷。

## 用 UBSan 抓出來

**UndefinedBehaviorSanitizer** 在每個可疑運算旁插入檢查：

```c
#include <limits.h>
#include <stdio.h>

int main(int argc, char **argv) {
    (void)argv;
    int big = INT_MAX - 1 + argc;           /* 不帶參數執行時 argc 是 1 */
    int a[4] = {0};
    printf("add   %d\n", big + 1);
    printf("shift %d\n", 1 << (31 + argc));
    printf("index %d\n", a[3 + argc]);
}
```

```
$ clang -O1 -g -fsanitize=undefined ub.c -o ub && ./ub
ub.c:8:30: runtime error: signed integer overflow: 2147483647 + 1 cannot be represented in type 'int'
ub.c:9:28: runtime error: shift exponent 32 is too large for 32-bit type 'int'
ub.c:10:26: runtime error: index 4 out of bounds for type 'int[4]'
```

（省略各項的 `SUMMARY` 行。）預設會報告後繼續執行。CI 裡應該加 `-fno-sanitize-recover=all`，第一個錯誤就以非零狀態結束。

它也能當成防禦手段。`-fsanitize-trap=all` 不印訊息，直接執行一個非法指令。`grows` 會變成：

```asm
grows:
	mov	ecx, edi
	inc	ecx
	jo	.LBB0_1
	xor	eax, eax
	cmp	ecx, edi
	setg	al
	ret
.LBB0_1:
	ud1	eax, dword ptr [eax]
```

`jo` 在溢位時跳到 `ud1`，程序立即終止。無聲的錯誤變成看得見的當機。

UBSan 的限制是**只看得到實際執行到的路徑**，而且不涵蓋所有 UB。讀取未初始化的記憶體要用 MemorySanitizer，越界與釋放後使用要用 AddressSanitizer。

## 踩雷集錦

1. **「先溢位再檢查」**：`if (a + b < a)` 對有號數無效，編譯器可以直接刪掉。要在運算前檢查，或用 `__builtin_add_overflow(a, b, &r)`；C23 另有 `<stdckdint.h>` 的 `ckd_add`。
2. **「UB 只影響那一行」**：不是。LLVM 的 UB 手冊明說立即 UB 可以「時光旅行」，連先前的 I/O 都不保證保留。本章的 null 檢查，也是被另一行的 UB 刪掉的。
3. **「`-O0` 測過就沒事」**：`-O0` 較少利用這些假設，所以它特別擅長**隱藏** UB。它也不是「完全照字面執行」的保證，練習 1 的 gcc 就是反例。
4. **「poison 和 undef 是同一件事的兩個名字」**：`and x, 0` 就給出不同答案。讀論文或舊 pass 時，先確認它說的是哪一個。
5. **「`freeze` 會把 poison 變成 0」**：它給的是任意固定值。`llubi` 換一個 `--seed`，同一行就得到不同數字。
6. **「把 `select %a, %b, false` 改成 `and %a, %b` 只是換寫法」**：`%a` 為假時，前者擋住 `%b` 的毒，後者不擋。LLVM 只在能證明安全時才換，例如 `%b` 有 `noundef`。

## 進階：寫 pass 時的旗標責任

下一章開始寫 pass。改寫指令時，最容易出錯的就是 `nsw`、`nuw`、`inbounds` 這些**會產生 poison 的旗標**。規則可以濃縮成一句：**新指令產生 poison 的情況，不能比舊指令多。**

例子：`(a +nsw b) +nsw c` 改成 `a + (b + c)`。取 `a=-1, b=INT_MAX, c=1`，原式依序得到 `INT_MAX-1` 與 `INT_MAX`，沒有溢位；新的 `b + c` 卻溢位了。所以新指令不能照抄 `nsw`。Reassociate 這類 pass 遇到這種情況會把旗標丟掉。

不確定時，丟掉旗標永遠是對的，代價只是少一點最佳化機會。想確定的話，用工具證明：[Ch 36](./36-translation-validation.md) 的 Alive2 會窮舉或用 SMT 求解器找反例。2017 年的論文 *Taming Undefined Behavior in LLVM* 指出，當時 LLVM 自己的不同 pass 對 undef 與 poison 的解讀互相矛盾，並提出 freeze；LLVM 10 正式加入這個指令。

## 動手練習

1. 執行 `ovf.c` 的四種組合：clang／gcc 搭配 `-O0`／`-O2`。預測每一格，再比對。
2. 把 `poison_run.ll` 的 `br` 前插入 `%fr = freeze i32 %p`，讓 `icmp` 使用 `%fr`。用 `llubi --verbose` 執行，再試 `--seed=1`。哪些行改變了？
3. 用 `__builtin_add_overflow` 重寫 `grows`，讓它在溢位時回傳 0，並確認 `-O2` 的組語有保留檢查。

<details>
<summary>練習 1、2 解答</summary>

練習 1：clang 在 `-O0` 是 0、`-O2` 是 1；gcc 11 在 `-O0` 和 `-O2` **都是** 1。gcc 在 `-O0` 也會做一部分運算式化簡。所以連「`-O0` 不最佳化」都只是大致的說法。

練習 2：不再有 UB。`%p` 仍是 poison，`%fr` 變成固定的整數，之後的比較與分支都正常：

```
  %fr = freeze i32 %p => i32 -884876226
  %cmp = icmp sgt i32 %fr, 0 => F
  br i1 %cmp, label %a, label %b jump to %b
  ret i32 1
Exiting function: main
```

`--seed=1` 時，`%fr` 變成 -1150783640。兩個結果都合法，正確的程式不能依賴其中任何一個。

</details>

## 本章重點整理

- UB 是隱含的保證，編譯器拿它當事實推導。
- 立即 UB 不能提前執行；poison 讓運算可以提前，把後果延到真正被依賴的時候。
- undef 每次使用都可能不同，23.x 已棄用它，只剩讀取未初始化記憶體。
- freeze 挑一個固定值，讓分支等操作變安全，代價是失去資訊。
- 原始碼有檢查，不代表執行檔有檢查。

## 自我檢核

- [ ] 不看筆記，向同事解釋為什麼 `x + 1 > x` 會被換成 1，而無號版本不會。
- [ ] 為什麼 LLVM 不把有號溢位定成立即 UB？用提前計算的例子說明。
- [ ] 給你一段「先解參考、後檢查 null」的程式，你會怎麼確認目前的執行檔有沒有保留檢查？為什麼這樣仍不夠？
- [ ] loop unswitching 少了 freeze，會在哪一組輸入出錯？
- [ ] 什麼時候你會在正式版本開啟 `-fwrapv` 或 trap 模式的 UBSan？

## 延伸閱讀

### 官方文件

- **[LLVM IR Undefined Behavior (UB) Manual](https://llvm.org/docs/UndefinedBehavior.html)**
  - **讀哪裡**：整篇，不長。本章的分級與 unswitch 例子都以它為本。
- **[UndefinedBehaviorSanitizer](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html)** — Clang 文件
  - **讀哪裡**：「Available checks」與 trap、minimal runtime 的說明，用來決定正式環境要開哪些。

### 論文

- **[Taming Undefined Behavior in LLVM](https://sf.snu.ac.kr/publications/undefllvm.pdf)** — Juneyoung Lee 等，PLDI 2017
  - **核心貢獻**：找出 LLVM 舊語意的矛盾，提出 poison 加 freeze 的模型。
  - **讀哪裡**：前面談問題與提案的章節；形式語意可略過。前提是讀完本章。
- **[Towards Optimization-Safe Systems](https://people.csail.mit.edu/nickolai/papers/wang-stack.pdf)** — Xi Wang 等，SOSP 2013
  - **核心貢獻**：把「因 UB 而可能被刪掉的程式碼」定義為不穩定程式碼，並用工具在真實專案裡找出來。
  - **讀哪裡**：引言與案例分析。適合有資安背景的讀者。

### 技術文章

- **[What Every C Programmer Should Know About Undefined Behavior](https://blog.llvm.org/2011/05/what-every-c-programmer-should-know.html)** — Chris Lattner（LLVM 創始者），2011，共三篇
  - **讀哪裡**：第一篇談 UB 帶來的最佳化。
- **[Fun with NULL pointers, part 1](https://lwn.net/Articles/342330/)** — LWN，2009
  - **學到什麼**：CVE-2009-1897 的完整始末，包含多層防護如何同時失效。

現在你知道改寫 IR 時要守哪些規則。是時候自己動手寫一個 pass 了。

→ [Ch 9 第一個 LLVM pass](./09-first-llvm-pass.md)
