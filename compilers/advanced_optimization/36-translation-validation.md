# Ch 36 — Translation validation 與 Alive2

> **目標**：能說清楚「最佳化是對的」到底是什麼意思，用 z3 親手證明或反駁一條 peephole 規則，並能用 Alive2 檢查 LLVM 的轉換，同時知道它的保證到哪裡為止。

> **環境**：LLVM 23.1.8、venv 中的 `z3-solver`，WSL2 Ubuntu 22.04。`alive-tv` 是自行建置的（commit efddfc4，2026-08-08），做法見後文；不想建置可以用官方的線上版。

## 為什麼需要這個？

[Ch 35](./35-compiler-fuzzing.md) 的差分測試只看有執行到的輸入。一條 32 位元的規則有兩個變數，就有 2^64 種輸入。[Ch 34](./34-miscompile-anatomy.md) 的 `ctlz` 規則在 32 位元下完全正確，換成 24 位元才錯，剛好測到的機會並不高。

能不能換個問法，不問「這組輸入對不對」，而是問「有沒有任何一組輸入會錯」？

歷史上有兩條路：

- **驗證編譯器本身**。證明編譯器對所有程式都正確。[CompCert](https://compcert.org/) 走這條路，代價是每個最佳化都要附上機器檢查的證明，很難套用到 LLVM 這種每天都在改的專案。
- **驗證每一次編譯**。不管編譯器怎麼寫，只檢查「這一次」的輸入和輸出是否相符。這叫 **translation validation**（轉換驗證），由 Pnueli 等人在 1998 年提出。Necula 在 2000 年把它用在 GCC 上，檢查編譯 Linux kernel 過程中的轉換。

第二條路不需要理解最佳化器怎麼想，只看結果。Alive2 就是這個想法在 LLVM 上的實作。

## 先建立直覺：請一個專門唱反調的人

```
     最佳化前 src               最佳化後 tgt
          \                        /
           v                      v
      翻譯成公式 S(x)       翻譯成公式 T(x)
                  \            /
                   v          v
       問 solver：「找一個 x，讓 T(x) 不能取代 S(x)」
                        |
            +-----------+-----------+
            |                       |
       unsat：找不到             sat：就是這個 x
       轉換正確                  反例，拿去執行驗證
```

注意問題是反著問的。我們請 solver 盡全力找碴，它找不到，才算通過。

> 如果你對 SMT solver 還不熟，可以先看 [sat_smt 課程](../../programming/sat_smt/README.md)。這裡用到的部分是：給 z3 一組限制，它回答 `sat`（有解，附上一組解）或 `unsat`（無解）。[Ch 26](./26-superoptimization.md) 也用過同樣的技巧。

這個比喻的限制：唱反調的人只懂你翻譯給他的公式。語意翻錯了，他的「找不到」就沒有意義。

## 不是等價，而是 refinement

直覺上，「轉換正確」就是兩邊相等。看這個例子：

```llvm
define i8 @src(i8 %x, i8 %y) {
  %q = udiv i8 %x, %y
  ret i8 %q
}
define i8 @tgt(i8 %x, i8 %y) {
  %z = icmp eq i8 %y, 0
  br i1 %z, label %zero, label %nonzero
zero:
  ret i8 42
nonzero:
  %q = udiv i8 %x, %y
  ret i8 %q
}
```

`tgt` 在 `y = 0` 時回傳 42，`src` 則是除以 0，屬於 UB。兩者不相等。但這個轉換是**合法**的，因為 `src` 在 `y = 0` 時沒有任何保證，目標愛給什麼都行。

請 `alive-tv` 兩個方向都檢查：

```
$ alive-tv --bidirectional zero.ll
...
Transformation seems to be correct!

Reverse transformation doesn't verify!

ERROR: Source is more defined than target
...
Example:
i8 %x = poison
i8 %y = #x00 (0)
```

正向可以，反向不行。所以關係有方向性，稱為 **refinement**（精煉）：目標的每一種行為，都必須是來源允許的行為。

對沒有記憶體、沒有 `undef` 的純運算，規則可以列成一張表：

| 來源的結果 | 目標可以是什麼 |
|---|---|
| UB | 任何東西 |
| poison | 任何值，或 poison；不可以是 UB |
| 值 v | 只能是 v |

從上到下，自由度越來越小。最佳化可以讓程式**往下走**，也就是變得更確定，不可以往上走。

為什麼不乾脆要求相等？因為大量有用的最佳化都會失去資格。`x +nsw 1 > x` 變成 `true` 就不相等：來源在 `INT_MAX` 時是 poison，目標是 1。要求相等，[Ch 8](./08-ub-poison-freeze.md) 講的那些利用 UB 的最佳化就全部不能做。

## 動手寫一個迷你驗證器

把 refinement 寫成 z3 公式。每個 IR 值用兩個變數表示：位元樣式 `bv`，以及「是不是 poison」的旗標。

違反 refinement 的條件是：

```
來源不是 poison  而且  （目標是 poison  或  兩邊的值不同）
```

```python
"""用 z3 驗證 peephole：值 + poison 旗標，檢查 tgt 是否 refine src。"""
import z3

W = 8                                       # 用 8 位元，求解快，反例也好讀
TRUE, FALSE = z3.BoolVal(True), z3.BoolVal(False)


class Val:
    """一個 IR 值：bv 是位元樣式，poison 為真時 bv 沒有意義。"""
    def __init__(self, bv, poison=FALSE):
        self.bv, self.poison = bv, poison


def const(n):
    return Val(z3.BitVecVal(n, W))


def binop(f):
    """一般運算：任一運算元是 poison，結果就是 poison。"""
    return lambda a, b: Val(f(a.bv, b.bv), z3.Or(a.poison, b.poison))


add = binop(lambda x, y: x + y)
sub = binop(lambda x, y: x - y)
mul = binop(lambda x, y: x * y)
and_ = binop(lambda x, y: x & y)


def add_nsw(a, b):                          # 有號溢位時產生 poison
    r = add(a, b)
    ok = z3.And(z3.BVAddNoOverflow(a.bv, b.bv, True), z3.BVAddNoUnderflow(a.bv, b.bv))
    return Val(r.bv, z3.Or(r.poison, z3.Not(ok)))


def shl(a, b):                              # 位移量 >= 位寬時產生 poison
    return Val(a.bv << b.bv, z3.Or(a.poison, b.poison, z3.UGE(b.bv, W)))


def ashr(a, b):
    return Val(a.bv >> b.bv, z3.Or(a.poison, b.poison, z3.UGE(b.bv, W)))


def lshr(a, b):
    return Val(z3.LShR(a.bv, b.bv), z3.Or(a.poison, b.poison, z3.UGE(b.bv, W)))


def sdiv(a, b):                             # 除以 0 是立即 UB；這裡只用常數除數
    return Val(a.bv / b.bv, z3.Or(a.poison, b.poison))


def icmp(f):
    return lambda a, b: Val(z3.If(f(a.bv, b.bv), z3.BitVecVal(1, W), z3.BitVecVal(0, W)),
                            z3.Or(a.poison, b.poison))


slt = icmp(lambda x, y: x < y)
sgt = icmp(lambda x, y: x > y)


def select(c, a, b):                        # 沒被選到的那一邊是 poison 也沒關係
    return Val(z3.If(c.bv != 0, a.bv, b.bv),
               z3.Or(c.poison, z3.If(c.bv != 0, a.poison, b.poison)))


def freeze(a, fresh):                       # poison 變成某個固定的任意值
    return Val(z3.If(a.poison, fresh, a.bv), FALSE)


def verify(name, src, tgt, pre=TRUE):
    x, y = z3.BitVecs("x y", W)
    px, py = z3.Bools("x_poison y_poison")
    X, Y = Val(x, px), Val(y, py)
    s, t = src(X, Y), tgt(X, Y)
    solver = z3.Solver()
    solver.add(pre(x, y) if callable(pre) else pre)
    # 違反 refinement：來源不是 poison，而且（目標是 poison，或值不同）
    solver.add(z3.Not(s.poison), z3.Or(t.poison, s.bv != t.bv))
    if solver.check() == z3.unsat:
        print(f"正確   {name}")
        return
    m = solver.model()
    ev = lambda e: m.eval(e, model_completion=True)
    show = lambda v: "poison" if z3.is_true(ev(v.poison)) else ev(v.bv).as_signed_long()
    print(f"錯誤   {name}")
    print(f"       x={show(X)} y={show(Y)}：來源 {show(s)}，目標 {show(t)}")


if __name__ == "__main__":
    verify("x * 8            -> x << 3",
           lambda x, y: mul(x, const(8)), lambda x, y: shl(x, const(3)))
    verify("(x + y) - y      -> x",
           lambda x, y: sub(add(x, y), y), lambda x, y: x)
    verify("x sdiv 4         -> x ashr 2",
           lambda x, y: sdiv(x, const(4)), lambda x, y: ashr(x, const(2)))
    verify("x sdiv 4         -> (x + ((x ashr 7) lshr 6)) ashr 2",
           lambda x, y: sdiv(x, const(4)),
           lambda x, y: ashr(add(x, lshr(ashr(x, const(7)), const(6))), const(2)))
    verify("x + 1 > x        -> true",
           lambda x, y: sgt(add(x, const(1)), x), lambda x, y: const(1))
    verify("x +nsw 1 > x     -> true",
           lambda x, y: sgt(add_nsw(x, const(1)), x), lambda x, y: const(1))
    verify("(x shl y) lshr y -> x",
           lambda x, y: lshr(shl(x, y), y), lambda x, y: x)
    verify("x + y            -> x +nsw y",
           add, add_nsw)
    verify("x +nsw y         -> x + y",
           add_nsw, add)
    verify("select x, y, 0   -> x & y      （x 是 0 或 1，y 也是）",
           lambda x, y: select(x, y, const(0)), and_,
           lambda x, y: z3.And(z3.ULE(x, 1), z3.ULE(y, 1)))
    f = z3.BitVec("fresh", W)
    verify("select x, y, 0   -> x & freeze y（同上）",
           lambda x, y: select(x, y, const(0)), lambda x, y: and_(x, freeze(y, f)),
           lambda x, y: z3.And(z3.ULE(x, 1), z3.ULE(y, 1), z3.ULE(f, 1)))
```

```
$ python3 peep.py
正確   x * 8            -> x << 3
正確   (x + y) - y      -> x
錯誤   x sdiv 4         -> x ashr 2
       x=-99 y=0：來源 -24，目標 -25
正確   x sdiv 4         -> (x + ((x ashr 7) lshr 6)) ashr 2
錯誤   x + 1 > x        -> true
       x=127 y=0：來源 0，目標 1
正確   x +nsw 1 > x     -> true
錯誤   (x shl y) lshr y -> x
       x=5 y=6：來源 1，目標 5
錯誤   x + y            -> x +nsw y
       x=-128 y=-128：來源 0，目標 poison
正確   x +nsw y         -> x + y
錯誤   select x, y, 0   -> x & y      （x 是 0 或 1，y 也是）
       x=0 y=poison：來源 0，目標 poison
正確   select x, y, 0   -> x & freeze y（同上）
```

### 讀懂這些結果

**除法與位移。** `-99 / 4` 在 C 裡往 0 捨入，得到 -24。算術右移往負無窮捨入，得到 -25。編譯器的解法是先對負數加上 3（也就是 4 - 1）再位移。式子裡的 7 是位寬減 1，用來取出符號；6 是位寬減 2，讓負數得到 `0b11 = 3`、非負數得到 0。這個序列在 [Ch 39](./39-reversing-optimized-binaries.md) 會從組語裡認出來。

**nsw 的兩個方向。** 丟掉 `nsw` 是對的，憑空加上 `nsw` 是錯的。前者讓結果更確定，後者把一個正常的值變成 poison。寫 pass 時移動運算、合併運算之後忘了清掉 `nsw`，就是犯了後面這種錯。

**select 變 and。** 在真假值上，`x ? y : 0` 和 `x & y` 的真值表一模一樣。反例卻是 `x = 0, y = poison`。`select` 沒有選 `y`，所以不受影響；`and` 會讀 `y`，於是整個結果變成 poison。這對應 C 的短路求值：

```c
if (p != NULL && p->len > 0) ...
```

左邊是假時，右邊根本不該被看。補上 `freeze` 就能修好，因為它把 poison 固定成某個任意的值，而 `0 & 任意值` 是 0。

### 三個實作細節

- **sdiv 除以 0**。LLVM 規定這是立即 UB，不只是 poison。這支程式只處理常數除數，避開了這件事。要支援變數除數，得再加一個 UB 旗標，像[練習 E](./practice-e-find-miscompile.md) 的解答那樣。
- **freeze 的「任意值」**。`fresh` 是一個自由變數。嚴格來說，這個任意值在目標側應該被解讀成「不論選到什麼，都要合法」。這裡因為是在找反例，讓 solver 自由挑 `fresh` 正好表達這個意思。若 `freeze` 出現在**來源**側，就變成「存在一個選擇能配合目標」，公式會出現量詞，不能照抄這個寫法。
- **位寬**。程式用 8 位元。把 `W` 改成 32，並把 7、6 改成 31、30，本機跑出來的對錯判定完全相同，整支不到 1 秒。但 Ch 34 已經示範過，8 位元正確**不代表**其他位寬正確，要對實際使用的位寬各跑一次。

## 底層機制：Alive2 做了哪些你不想自己做的事

我們的迷你驗證器只懂直線的整數運算。真實的 LLVM IR 還有分支、迴圈、記憶體、浮點數、向量與函式呼叫。

```
src.ll ──解析（用 LLVM 的函式庫）──> Alive IR
                                      |
                       迴圈展開固定次數（預設 0，可調）
                                      |
              逐條指令編碼：值 + poison + 該路徑的 UB 條件
                                      |
              記憶體：區塊編號 + 位移，內容用 SMT array 表示
                                      |
tgt.ll ──────────── 同樣處理 ─────────┤
                                      v
                    依序檢查：UB → 回傳值 → 記憶體
                                      |
                                   交給 Z3
```

### 取得 alive-tv

最省事的是官方的 [Compiler Explorer 實例](https://alive2.llvm.org/ce/)：左邊貼 IR，右邊看結果，本章的玩具例子都能貼上去跑。注意內容會送到外部伺服器，公司程式碼不要貼。

想在本機跑，需要 `re2c`、`ninja`、Z3 的開發檔，以及系統的 zlib 與 libxml2 開發檔。Alive2 緊跟 LLVM 主線，要挑和你的 LLVM 版本時間相近的 commit。以下是本章實際使用的步驟：

```bash
source ~/advopt/env.sh
export MAMBA_ROOT_PREFIX=~/advopt/mamba
micromamba create -y -n alive -c conda-forge re2c ninja z3-solver zstd zstd-static
E=$MAMBA_ROOT_PREFIX/envs/alive;  export PATH=$PATH:$E/bin

git clone https://github.com/AliveToolkit/alive2.git && cd alive2
git checkout efddfc4
# 官方要求 LLVM 以 RTTI 建置，預編譯的 LLVM 沒有。只用 alive-tv 時實測可略過這個檢查
sed -i 's/if (NOT LLVM_ENABLE_RTTI)/if (FALSE)/' CMakeLists.txt

cmake -G Ninja -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TV=1 \
  -DLLVM_DIR=$ADVOPT/llvm/lib/cmake/llvm \
  -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
  -DZ3_INCLUDE_DIR=$E/include -DZ3_LIBRARIES=$E/lib/libz3.so \
  -Dzstd_INCLUDE_DIR=$E/include -Dzstd_LIBRARY=$E/lib/libzstd.so \
  -Dzstd_STATIC_LIBRARY=$E/lib/libzstd.a \
  -DCMAKE_EXE_LINKER_FLAGS=-fuse-ld=lld -DCMAKE_SHARED_LINKER_FLAGS=-fuse-ld=lld \
  -DCMAKE_MODULE_LINKER_FLAGS=-fuse-ld=lld -DCMAKE_CXX_FLAGS=-Wno-error
ninja -C build -j4 alive-tv        # 本機約 1 分半
```

略過 RTTI 檢查**不是官方支援的組合**。它在這台機器上能連結也能跑，但只適合學習。要拿結果當依據，請自己建置一份開啟 RTTI 的 LLVM，或用線上版複核。

### 檢查真實的 LLVM bug

檔案裡若有名為 `src` 和 `tgt` 的函式，`alive-tv` 會比較它們。只給一個檔案加上 `--passes`，它會自己跑 LLVM 最佳化再驗證。對 Ch 34 那個 bug：

```
$ alive-tv --disable-undef-input issue.ll --passes=instcombine
...
Transformation doesn't verify!

ERROR: Value mismatch

Example:
i24 %x = #x400100 (4194560)

Source:
i24 %neg = #xbfff00 (12582656, -4194560)
i24 %p = #x000100 (256)
i24 %c = #x00000f (15)
i24 %r = #x000018 (24)

Target:
i24 %r = #x000008 (8)
```

沒有測資、沒有猜測，它自己找到 `x = 0x400100`。把 `i24` 換成 `i16`、`i32`、`i64`（常數也跟著改成位寬減 1），三個都是 `Transformation seems to be correct!`。這就是修正 PR 加上「位寬必須是 2 的冪」的依據。

### 把 pass 一個一個驗

Ch 34 提過，bisect 指到的是「讓錯誤顯現」的 pass。逐 pass 驗證則直接問每一步對不對：

```bash
#!/bin/bash
# 用法：perpass.sh <檔案.ll> <pass>...   一次跑一個 pass，每一步都驗證
cur=$1; shift
for p in "$@"; do
    opt -S -passes="$p" "$cur" -o "step-$p.ll"
    result=$($TV --disable-undef-input "$cur" "step-$p.ll" |
             grep -E '^(ERROR|Transformation seems)' | sort -u | tr '\n' ' ')
    printf '%-14s %s\n' "$p" "$result"
    cur=step-$p.ll
done
```

```
$ TV=./alive-tv bash perpass.sh stage.ll sroa early-cse simplifycfg instcombine gvn
sroa           Transformation seems to be correct!
early-cse      Transformation seems to be correct!
simplifycfg    Transformation seems to be correct! (syntactically equal)
instcombine    ERROR: Value mismatch
gvn            Transformation seems to be correct! (syntactically equal)
```

`stage.ll` 是只含 `tag` 函式的 C 檔用 `-O2 -Xclang -disable-llvm-passes -fno-strict-aliasing` 產生的。少了 `-fno-strict-aliasing`，第一步會得到 `Unsupported metadata: 1`，因為 IR 帶著 Alive2 不支援的 TBAA metadata。**不支援和不正確是兩回事**，看輸出時要分清楚。

### 記憶體

```llvm
; 刪掉馬上被蓋掉的 store
define void @src_dse(ptr %p) {
  store i32 1, ptr %p
  store i32 2, ptr %p
  ret void
}
define void @tgt_dse(ptr %p) {
  store i32 2, ptr %p
  ret void
}

; 中間多了一次可能同位址的 load
define i32 @src_dse2(ptr %p, ptr %q) {
  store i32 1, ptr %p
  %v = load i32, ptr %q
  store i32 2, ptr %p
  ret i32 %v
}
define i32 @tgt_dse2(ptr %p, ptr %q) {
  %v = load i32, ptr %q
  store i32 2, ptr %p
  ret i32 %v
}
```

第一對通過。第二對被拒絕，反例是 `%p` 和 `%q` 指到同一個位址：來源讀到 1，目標讀到更早之前的內容。這就是 [Ch 7](./07-alias-analysis.md) 說的，沒有別名資訊就不能刪 store。

## 界限：「seems to be correct」為什麼要加 seems

看這個迴圈，目標故意在 `i = 12` 時少加一次：

```llvm
; 從 0 加到 n-1；目標在 i = 12 時偷偷少加
define i32 @src(i32 %n) {
entry:
  br label %head
head:
  %i = phi i32 [ 0, %entry ], [ %i1, %body ]
  %s = phi i32 [ 0, %entry ], [ %s1, %body ]
  %c = icmp ult i32 %i, %n
  br i1 %c, label %body, label %exit
body:
  %s1 = add i32 %s, %i
  %i1 = add i32 %i, 1
  br label %head
exit:
  ret i32 %s
}
define i32 @tgt(i32 %n) {
entry:
  br label %head
head:
  %i = phi i32 [ 0, %entry ], [ %i1, %body ]
  %s = phi i32 [ 0, %entry ], [ %s1, %body ]
  %c = icmp ult i32 %i, %n
  br i1 %c, label %body, label %exit
body:
  %bug = icmp eq i32 %i, 12
  %d = select i1 %bug, i32 0, i32 %i
  %s1 = add i32 %s, %d
  %i1 = add i32 %i, 1
  br label %head
exit:
  ret i32 %s
}
```

```
$ alive-tv --disable-undef-input --src-unroll=8 --tgt-unroll=8 loop.ll
Transformation seems to be correct!
$ alive-tv --disable-undef-input --src-unroll=16 --tgt-unroll=16 loop.ll
Transformation doesn't verify!

ERROR: Value mismatch

Example:
i32 %n = #x0000000d (13)
...
Source value: #x0000004e (78)
Target value: #x00000042 (66)
```

展開 8 次時，超過 8 圈的執行被排除在公式之外，錯誤在第 13 圈才發生，所以看不到。這稱為**有界驗證**（bounded verification）：報錯可信，沒報錯只代表界限內沒有錯。Alive2 論文也說明，驗證向量化時可能要展開到 64 次，因為目標的一圈會吃掉來源的很多圈。

其他限制：

- **只看單一函式**。Alive2 做的是函式內的檢查，跨函式最佳化（例如根據所有呼叫端移除參數）會誤報或無法處理。
- **可能逾時**。32 或 64 位元的乘法、除法對 SMT solver 很難，常見結果是 `failed-to-prove`。那代表不知道，不是正確。
- **信任基礎不是零**。Z3、LLVM 的解析器、Alive2 對語意的編碼都可能有錯。論文記錄他們在過程中也找到 Z3 自己的 soundness bug。
- **不管機器碼**。它驗的是 IR 到 IR。Ch 34 的 `pmulhw` 錯誤發生在後端，這裡看不到。

## 對比與取捨

| 方法 | 涵蓋的輸入 | 涵蓋的程式 | 成本 | 適合 |
|---|---|---|---|---|
| 單元測試 | 你想到的 | 你想到的 | 低 | 防止舊錯復發 |
| 差分 fuzzing | 抽樣 | 抽樣 | 低到中 | 整個編譯器，含後端 |
| 手寫 z3 | 全部（固定位寬） | 一條規則 | 中 | 設計新 peephole |
| Alive2 | 全部（界限內） | 每次編譯的單一函式 | 中 | LLVM IR 轉換 |
| 驗證過的編譯器 | 全部 | 全部 | 很高 | 飛控、加密等高保證場景 |

為什麼 LLVM 社群選 Alive2，沒有把 InstCombine 全部改寫成有證明的版本？因為 Alive2 不要求改動 LLVM。它可以當作 code review 的一部分：提交新的 fold 時附上 Alive2 連結，已經是 InstCombine 的慣例。

## 踩雷集錦

1. **「驗證就是檢查相等」**：是 refinement，有方向。用相等會拒絕大量合法最佳化，方向搞反則會放過真正的錯。
2. **「真值表一樣就能換」**：`select x, y, false` 與 `and x, y` 在 poison 上不同。IR 的值域不只有 0 和 1。
3. **「8 位元證過，其他位寬也成立」**：Ch 34 的規則在 8、16、32 位元成立，在 24 位元不成立。
4. **「沒有報錯就是正確」**：先看是 `correct`、`failed-to-prove`，還是 `Unsupported`，再看有沒有迴圈、展開了幾次。
5. **「加上 `--disable-poison-input` 讓它通過就好」**：這個旗標假設輸入不是 poison，等於替呼叫端做保證。用它縮小反例可以，用它宣稱規則正確不行。

## 進階：從驗證到搜尋

驗證器有了，就能反過來用：列舉候選的目標序列，一個一個丟給驗證器，留下通過的。這就是 [Ch 26](./26-superoptimization.md) superoptimizer 的核心迴圈。它的品質完全取決於驗證器：若語意編碼漏了 poison，搜尋會很有效率地找出一堆錯誤的「最佳化」。

另一個方向是自動補前提。規則 `C1 * (C2 * x)` 在什麼條件下能保留 `nsw`？可以讓 solver 對大量常數分類，再歸納出一個邏輯條件。Alive-Infer（Menendez 與 Nagarakatte，PLDI 2017）做的就是這件事。

## 動手練習

先寫下你的預測，再跑驗證器：

```llvm
define i32 @src_a(i32 %x) {
  %m = mul nsw i32 %x, 2
  %r = sdiv i32 %m, 2
  ret i32 %r
}
define i32 @tgt_a(i32 %x) {
  ret i32 %x
}
define i32 @src_b(i32 %x) {
  %m = mul i32 %x, 2
  %r = sdiv i32 %m, 2
  ret i32 %r
}
define i32 @tgt_b(i32 %x) {
  ret i32 %x
}
define i32 @src_c(i32 %x, i32 %y, i32 %z) {
  %a = add nsw i32 %x, %y
  %r = add nsw i32 %a, %z
  ret i32 %r
}
define i32 @tgt_c(i32 %x, i32 %y, i32 %z) {
  %a = add nsw i32 %y, %z
  %r = add nsw i32 %x, %a
  ret i32 %r
}
```

1. 三對轉換 a、b、c，哪些正確？
2. 對錯的那些，提出一個修正，再驗證一次。
3. 在 `peep.py` 加入 `mul_nsw`，驗證 `(x *nsw 2) sdiv 2 -> x`。

<details>
<summary>點開答案</summary>

- a 正確。`nsw` 保證乘法沒有溢位，除回來就是 `x`。
- b 錯誤。Alive2 給的反例是 `x = -2147483647`：乘 2 溢位得到 2，除以 2 得到 1。
- c 錯誤。反例是 `x = -2147483648, y = 8, z = 2147483640`。來源 `(x + y) + z` 沒有溢位，目標先算 `y + z = 2147483648` 就溢位成 poison。修法是兩個 `add` 都拿掉 `nsw`。

c 是 reassociate 類 pass 的經典陷阱：每次改變加法的結合順序，都要重新考慮 `nsw`。

</details>

## 本章重點整理

- 正確的轉換滿足 refinement：目標的行為必須是來源允許的行為之一。UB 最自由，具體值最嚴格。
- 驗證的做法是請 solver 找反例；`unsat` 才是證明。
- poison 必須獨立編碼成一個旗標，否則會放過 `select` 變 `and` 這類真實錯誤。
- Alive2 是有界、單一函式、IR 層級的檢查。它報錯時要認真看，沒報錯時要看清楚界限。

## 自我檢核

- [ ] 用自己的話說明：為什麼把 `x / y` 換成「`y` 為 0 時回傳 42」是合法的？反過來呢？
- [ ] 不看筆記，寫出「違反 refinement」的邏輯式。
- [ ] 為什麼加上 `freeze` 能讓 `select` 變 `and` 成立？代價是什麼？
- [ ] 有人說「Alive2 驗過我的向量化 pass」。你會問他哪兩個問題？
- [ ] 什麼情況你會選 fuzzing，而不是 Alive2？

## 延伸閱讀

### 論文

- **[Alive2: Bounded Translation Validation for LLVM](https://users.cs.utah.edu/~regehr/alive2-pldi21.pdf)** — Lopes 等，PLDI（2021）
  - **核心貢獻**：把 LLVM IR（含記憶體、`undef`、迴圈）編碼成 SMT，在 LLVM 的測試集上找到並回報 47 個新 bug。
  - **讀哪裡**：第 3 節的 poison 與 undef 編碼、第 5 節的 refinement 定義、第 7 節的迴圈展開；第 4 節記憶體編碼較難，可以之後再看。
  - **和本章的關聯**：`peep.py` 是它第 3 節的極簡版。
- **[Provably Correct Peephole Optimizations with Alive](https://web.ist.utl.pt/nuno.lopes/pubs/alive-pldi15.pdf)** — Lopes 等，PLDI（2015）
  - **核心貢獻**：設計一個描述 peephole 的小語言，自動驗證並產生 C++，也找出 InstCombine 中的錯誤。
  - **讀哪裡**：第 2、3 節；Alive2 的前身，概念較單純，建議先讀這篇。
- **[Translation Validation for an Optimizing Compiler](https://people.eecs.berkeley.edu/~necula/Papers/tv_pldi00.pdf)** — Necula，PLDI（2000）
  - **讀哪裡**：摘要與第 1 節，看他如何說明「驗證每次編譯」比「驗證編譯器」划算。
  - **前提**：不需要懂 GCC 內部。

### 技術文章

- **[Alive2 Part 1: Introduction](https://blog.regehr.org/archives/1722)** — Lopes、Regehr（Embedded in Academia）
  - **讀哪裡**：整篇。線上版的操作、輸出格式、`src`/`tgt` 的例子都有。
  - **為什麼值得讀**：作者就是工具的開發者，本章除以 0 的例子改自這裡。
- **[Alive2 Part 2](https://blog.regehr.org/archives/1737)** — 同作者
  - **學到什麼**：如何把 Alive2 接到 LLVM 的單元測試，讓它持續抓出 miscompile。

驗證器告訴我們一條規則錯了。下一章看錯掉的規則落在 JIT 裡，會變成什麼等級的問題。

→ [Ch 37 — JIT 漏洞：範圍分析錯誤如何變成越界存取](./37-jit-vulnerabilities.md)
