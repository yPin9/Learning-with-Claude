# 練習 A — 寫一個會改 IR 的 pass

> **目標**：把 Ch 3–9 的東西接起來，寫出一個刪除多餘邊界檢查的 pass。完成後，你會用支配樹推導事實、用格的想法合併事實、安全地改寫 IR，並量出它的效果。

> **環境**：LLVM/clang 23.1.8、CMake 3.22、gcc 11.4，Linux x86-64。專案骨架與 lit、FileCheck 的準備方式見 [Ch 9](./09-first-llvm-pass.md)。

## 背景與動機

記憶體安全的寫法會替每次陣列存取加上檢查：

```c
static inline uint32_t get(struct buf b, uint32_t i) {
    if (i >= b.len) __builtin_trap();
    return b.data[i];
}
```

Rust、Go、Java、JavaScript 引擎都這樣做。代價是檢查往往重複。解析 20 位元組的標頭時，開頭已經確認過 `len >= 20`，後面每個位元組仍各查一次。

如果編譯器能證明檢查必定通過，就能拿掉它，安全性不變。這叫**邊界檢查消除（bounds check elimination, BCE）**。反過來說，如果編譯器**證明錯了**，拿掉的就是最後一道防線。JIT 引擎有一整類漏洞正是這樣來的，[Ch 33](./33-range-analysis-bce.md) 與 [Ch 37](./37-jit-vulnerabilities.md) 會深入。這個練習讓你先站在寫最佳化的那一邊，親手感受「多做一點」和「做錯」之間的距離。

## 任務規格

寫一個名叫 `rce`（redundant check elimination）的 function pass plugin。

**輸入**：任何合法的 SSA 形式 IR。

**要做的事**：當某個整數比較（`icmp`）的結果，可以由「支配它的條件分支」推導出來時，把它換成 `true` 或 `false`，並刪除該比較。

```
        %c = icmp ult %i, %n
        br %c, in, out
          /            \
   in: 這裡 i < n      out: 這裡 i >= n
   icmp ult %i,%n      icmp ult %i,%n
     → true              → false
```

必須支援：

1. **同一組運算元**，述詞可以不同，左右可以對調。例如已知 `i < n`，則 `n >= i` 為真。
2. **與常數比較**，而且要能合併多條事實。例如已知 `x > 3` 且 `x < 10`，則 `x < 20` 為真、`x == 0` 為假。

限制與驗收：

- 不能改動 CFG。留下 `br i1 true` 沒關係，那是其他 pass 的工作。
- `PreservedAnalyses` 必須誠實，要通過 `-verify-analysis-invalidation`。
- 只處理純量整數比較，向量可以跳過。
- 不能呼叫 LLVM 現成的蘊含分析（例如 `isImpliedByDomCondition`）。可以用 `ConstantRange` 和 `ICmpInst` 的述詞輔助函式。
- 通過下面的 `test/rce.ll`，包含三個**負面測試**。

## 期望輸出範例

正面例子。測試檔裡的 `@same` 在分支兩側各重算一次 `icmp ult i32 %i, %n`。`opt -load-pass-plugin=build/RCE.so -passes=rce -S` 之後：

```llvm
define void @same(i32 %i, i32 %n) {
  %c = icmp ult i32 %i, %n
  br i1 %c, label %in, label %out

in:                                               ; preds = %0
  call void @use(i1 true)
  ret void

out:                                              ; preds = %0
  call void @use(i1 false)
  ret void
}
```

邊界例子。`after` 可以從兩條路到達，其中一條不滿足 `i < n`，所以比較必須留著：

```llvm
define void @join(i32 %i, i32 %n) {
  %c = icmp ult i32 %i, %n
  br i1 %c, label %in, label %after

in:                                               ; preds = %0
  br label %after

after:                                            ; preds = %in, %0
  %a = icmp ult i32 %i, %n
  call void @use(i1 %a)
  ret void
}
```

## 測試檔

存成 `test/rce.ll`。先讀懂每個案例為什麼該過或不該過，再開始寫程式。

```llvm
; RUN: opt -load-pass-plugin=%plugin -passes=rce -verify-each \
; RUN:     -verify-analysis-invalidation -S %s 2>/dev/null | FileCheck %s

declare void @use(i1)

; 1. 同一個比較，分支兩側的答案相反
define void @same(i32 %i, i32 %n) {
; CHECK-LABEL: @same(
; CHECK:       in:
; CHECK-NEXT:    call void @use(i1 true)
; CHECK:       out:
; CHECK-NEXT:    call void @use(i1 false)
  %c = icmp ult i32 %i, %n
  br i1 %c, label %in, label %out
in:
  %a = icmp ult i32 %i, %n
  call void @use(i1 %a)
  ret void
out:
  %b = icmp ult i32 %i, %n
  call void @use(i1 %b)
  ret void
}

; 2. 運算元對調、述詞較弱：i < n 蘊含 n >= i 與 n != i
define void @swapped(i32 %i, i32 %n) {
; CHECK-LABEL: @swapped(
; CHECK:       in:
; CHECK-NEXT:    call void @use(i1 true)
; CHECK-NEXT:    call void @use(i1 true)
  %c = icmp ult i32 %i, %n
  br i1 %c, label %in, label %out
in:
  %a = icmp uge i32 %n, %i
  call void @use(i1 %a)
  %b = icmp ne i32 %n, %i
  call void @use(i1 %b)
  ret void
out:
  ret void
}

; 3. 兩條事實合起來才夠：x > 3 且 x < 10
define void @range(i32 %x) {
; CHECK-LABEL: @range(
; CHECK:       both:
; CHECK-NEXT:    call void @use(i1 true)
; CHECK-NEXT:    call void @use(i1 false)
; CHECK-NEXT:    [[U:%.*]] = icmp ult i32 %x, 7
; CHECK-NEXT:    call void @use(i1 [[U]])
  %lo = icmp ugt i32 %x, 3
  br i1 %lo, label %more, label %out
more:
  %hi = icmp ult i32 %x, 10
  br i1 %hi, label %both, label %out
both:
  %a = icmp ult i32 %x, 20
  call void @use(i1 %a)
  %b = icmp eq i32 %x, 0
  call void @use(i1 %b)
  %unknown = icmp ult i32 %x, 7
  call void @use(i1 %unknown)
  ret void
out:
  ret void
}

; 4. 負面測試：匯合之後事實不再成立
define void @join(i32 %i, i32 %n) {
; CHECK-LABEL: @join(
; CHECK:       after:
; CHECK-NEXT:    [[J:%.*]] = icmp ult i32 %i, %n
; CHECK-NEXT:    call void @use(i1 [[J]])
  %c = icmp ult i32 %i, %n
  br i1 %c, label %in, label %after
in:
  br label %after
after:
  %a = icmp ult i32 %i, %n
  call void @use(i1 %a)
  ret void
}

; 5. 負面測試：兩條邊指向同一個區塊，什麼都沒學到
define void @both_edges(i32 %i, i32 %n) {
; CHECK-LABEL: @both_edges(
; CHECK:       next:
; CHECK-NEXT:    [[E:%.*]] = icmp ult i32 %i, %n
; CHECK-NEXT:    call void @use(i1 [[E]])
  %c = icmp ult i32 %i, %n
  br i1 %c, label %next, label %next
next:
  %a = icmp ult i32 %i, %n
  call void @use(i1 %a)
  ret void
}

; 6. 負面測試：有號與無號不能互推
define void @signedness(i32 %i) {
; CHECK-LABEL: @signedness(
; CHECK:       in:
; CHECK-NEXT:    [[S:%.*]] = icmp ult i32 %i, 10
; CHECK-NEXT:    call void @use(i1 [[S]])
  %c = icmp slt i32 %i, 10
  br i1 %c, label %in, label %out
in:
  %a = icmp ult i32 %i, 10
  call void @use(i1 %a)
  ret void
out:
  ret void
}
```

`test/lit.cfg.py` 沿用 Ch 9 的版本，把 `FirstPass` 換成 `RCE`。

## 實作步驟建議

### Step 1：空的 pass 能載入

複製 Ch 9 的專案，把名稱換成 `RCE`，`run()` 只回傳 `PreservedAnalyses::all()`。確認 `-passes=rce` 可以執行，`lit` 會跑而且**失敗**。測試一開始就要是紅的。

### Step 2：從一條邊取得事實

寫一個函式：給一個區塊，回傳走進它時成立的比較，或「沒有」。先印出來觀察，不要急著改 IR。

思考：走 true 邊時是原本的述詞，走 false 邊時是什麼？

### Step 3：沿著支配樹傳遞

區塊 A 的入口事實，在所有被 A 支配的區塊裡都成立（為什麼？提示：SSA 的值不會改變）。用深度優先走訪支配樹，進入時加入事實，離開子樹時移除。

### Step 4：相同運算元的查詢與改寫

先只做規則 1，讓 `@same` 和 `@swapped` 通過。改寫用 RAUW 加刪除，記得走訪時刪除的陷阱。

### Step 5：常數範圍

`ConstantRange::makeExactICmpRegion(Pred, C)` 回傳「滿足 `x Pred C` 的所有 x」。每條事實是一個集合，把它們取交集，再看查詢的比較對整個交集是否恆真或恆假。

### Step 6：量測

編譯下面的 `hdr.c`，比較有無 `rce` 的比較數、機器碼大小與執行時間。

## 如果你卡住了

1. **`@join` 過不了**：你可能把「直接支配者的分支條件」當成事實。`after` 的直接支配者確實是那個分支所在的區塊，但走到 `after` 不一定經過 true 邊。要問的是「**這條邊**支不支配我」，不是「那個區塊支不支配我」。
2. **`@both_edges` 過不了**：`br %c, next, next` 有兩條邊進入同一個區塊。查一下 `getSinglePredecessor()` 與 `getUniquePredecessor()` 的差別。
3. **`@range` 只有一部分過**：逐條比對事實不夠。`x == 0` 只靠 `x < 10` 排除不了，要靠 `x > 3`。取交集就不必煩惱是哪一條起作用。
4. **`@signedness` 被誤刪**：有號的 `i < 10` 包含負數，負數當成無號時非常大。用 `makeExactICmpRegion` 會自然得到正確的集合，不要自己比大小。

## 量測用的程式

`bench/hdr.c`，把 IPv4 標頭的 20 個位元組兩兩合併相加：

```c
#include <stdint.h>

struct buf { const uint8_t *data; uint32_t len; };

static inline __attribute__((always_inline))
uint32_t get(struct buf b, uint32_t i) {
    if (i >= b.len)
        __builtin_trap();           /* 越界就中止，不讀取 */
    return b.data[i];
}

static inline __attribute__((always_inline))
uint32_t be16(struct buf b, uint32_t i) {
    return get(b, i) << 8 | get(b, i + 1);
}

/* 20 位元組的 IPv4 標頭：每兩個位元組一組相加 */
uint32_t hdr_sum(const uint8_t *data, uint32_t len) {
    struct buf b = { data, len };
    if (len < 20)
        return 0;
    return be16(b, 0)  + be16(b, 2)  + be16(b, 4)  + be16(b, 6)  + be16(b, 8) +
           be16(b, 10) + be16(b, 12) + be16(b, 14) + be16(b, 16) + be16(b, 18);
}
```

`bench/run.sh`，產生兩個版本：

```bash
#!/bin/bash
# 同一份前置 IR，只差有沒有 rce；兩邊都直接交給相同設定的後端。
set -e
cd "$(dirname "$0")"
clang -O1 -Xclang -disable-llvm-passes -emit-llvm -S hdr.c -o - |
    opt -passes='always-inline,function(sroa,instsimplify)' -S -o without.ll
opt -load-pass-plugin=../build/RCE.so -passes=rce -S without.ll -o with.ll
clang -O2 -c main.c -o main.o
for v in without with; do
    llc -O2 -align-loops=64 -relocation-model=pic -filetype=obj $v.ll -o $v.o
    clang main.o $v.o -o $v
    llvm-objdump -d --no-show-raw-insn $v.o > $v.s
    printf '%-8s icmp=%-3s  機器碼：條件跳躍=%-3s ud2=%-3s text=%s bytes\n' $v \
        "$(grep -c '= icmp' $v.ll)" \
        "$(grep -cE '\sj(a|b|e|ne|ae|be|l|g|le|ge)\s' $v.s)" "$(grep -c ud2 $v.s)" \
        "$(llvm-size $v.o | awk 'NR==2{print $1}')"
done
```

前置 pass 只做 inline、把 struct 拆成純量、以及摺疊 `0 + 1` 這種常數。這是刻意的：完整的 `-O2` 自己就會清掉這些檢查，看不出我們的貢獻。

`bench/main.c` 的計時方式：每輪呼叫 `hdr_sum` 10000 次（長度在 20–51 之間變動），跑 2000 輪，取最快的一輪除以呼叫次數。

<details>
<summary>點開 main.c</summary>

```c
#include <stdint.h>
#include <stdio.h>
#include <time.h>

uint32_t hdr_sum(const uint8_t *, uint32_t);
enum { CALLS = 10000 };

int main(void) {
    uint8_t pkt[64];
    for (int i = 0; i < 64; i++) pkt[i] = (uint8_t)(i * 37);
    double best = 1e300;
    uint32_t r = 0;
    for (int rep = 0; rep < 2000; rep++) {
        struct timespec a, b;
        clock_gettime(CLOCK_MONOTONIC, &a);
        for (int i = 0; i < CALLS; i++) r += hdr_sum(pkt, 20 + (i & 31));
        clock_gettime(CLOCK_MONOTONIC, &b);
        double ns = (b.tv_sec - a.tv_sec) * 1e9 + (b.tv_nsec - a.tv_nsec);
        if (ns < best) best = ns;
    }
    printf("%6.2f ns/call  result=%08x\n", best / CALLS, r);
}
```

</details>

## 完整參考解答

**寫完再看。** 至少先讓前三個測試通過，否則會錯過這個練習最有價值的部分。

<details>
<summary>點開 RCE.cpp</summary>

```cpp
#include "llvm/ADT/SmallVector.h"
#include "llvm/IR/ConstantRange.h"
#include "llvm/IR/Constants.h"
#include "llvm/IR/Dominators.h"
#include "llvm/IR/Instructions.h"
#include "llvm/IR/PassManager.h"
#include "llvm/IR/PatternMatch.h"
#include "llvm/Passes/PassBuilder.h"
#include "llvm/Plugins/PassPlugin.h"
#include "llvm/Support/raw_ostream.h"
#include <optional>

using namespace llvm;
using namespace llvm::PatternMatch;

namespace {

// 一條「在目前位置必定成立」的事實：LHS Pred RHS
struct Fact {
  CmpInst::Predicate Pred;
  Value *LHS, *RHS;
};

// 統一寫法：常數放右邊。這樣 10 > x 與 x < 10 會長得一樣。
Fact normalize(CmpInst::Predicate P, Value *L, Value *R) {
  if (isa<Constant>(L) && !isa<Constant>(R))
    return {CmpInst::getSwappedPredicate(P), R, L};
  return {P, L, R};
}

// 走進 BB 時，唯一的進入邊帶來什麼事實？
std::optional<Fact> factOnEntry(BasicBlock &BB) {
  BasicBlock *Pred = BB.getSinglePredecessor();   // 有兩條進入邊時回傳 null
  if (!Pred)
    return std::nullopt;
  auto *Br = dyn_cast<CondBrInst>(Pred->getTerminator());
  if (!Br)
    return std::nullopt;
  auto *Cmp = dyn_cast<ICmpInst>(Br->getCondition());
  if (!Cmp)
    return std::nullopt;
  bool OnTrueEdge = Br->getSuccessor(0) == &BB;
  auto P = OnTrueEdge ? Cmp->getPredicate() : Cmp->getInversePredicate();
  return normalize(P, Cmp->getOperand(0), Cmp->getOperand(1));
}

class Eliminator {
  DominatorTree &DT;
  SmallVector<Fact, 16> Facts;          // 當成堆疊使用，只放目前路徑上的事實
  unsigned Removed = 0;

  // true / false：比較結果已知；nullopt：不知道
  std::optional<bool> evaluate(ICmpInst &Cmp) {
    Fact Q = normalize(Cmp.getPredicate(), Cmp.getOperand(0), Cmp.getOperand(1));

    // 規則 1：兩邊運算元相同，只看述詞之間的蘊含關係
    for (const Fact &F : reverse(Facts)) {
      if (F.LHS == Q.LHS && F.RHS == Q.RHS)
        if (auto R = ICmpInst::isImpliedByMatchingCmp(F.Pred, Q.Pred))
          return R;
      if (F.LHS == Q.RHS && F.RHS == Q.LHS)
        if (auto R = ICmpInst::isImpliedByMatchingCmp(
                CmpInst::getSwappedPredicate(F.Pred), Q.Pred))
          return R;
    }

    // 規則 2：和常數比較，把所有事實的範圍取交集
    const APInt *C;
    if (!match(Q.RHS, m_APInt(C)))
      return std::nullopt;
    ConstantRange Known = ConstantRange::getFull(C->getBitWidth());
    for (const Fact &F : Facts) {
      const APInt *FC;
      if (F.LHS == Q.LHS && match(F.RHS, m_APInt(FC)))
        Known = Known.intersectWith(ConstantRange::makeExactICmpRegion(F.Pred, *FC));
    }
    if (Known.icmp(Q.Pred, ConstantRange(*C)))
      return true;
    if (Known.icmp(CmpInst::getInversePredicate(Q.Pred), ConstantRange(*C)))
      return false;
    return std::nullopt;
  }

  void visit(DomTreeNode *Node) {
    BasicBlock &BB = *Node->getBlock();
    size_t Mark = Facts.size();
    if (auto F = factOnEntry(BB))
      Facts.push_back(*F);

    for (Instruction &I : make_early_inc_range(BB)) {
      auto *Cmp = dyn_cast<ICmpInst>(&I);
      if (!Cmp || Cmp->getType()->isVectorTy())
        continue;
      if (auto Known = evaluate(*Cmp)) {
        Cmp->replaceAllUsesWith(ConstantInt::getBool(Cmp->getType(), *Known));
        Cmp->eraseFromParent();
        ++Removed;
      }
    }

    for (DomTreeNode *Child : Node->children())
      visit(Child);
    Facts.truncate(Mark);               // 離開子樹，事實失效
  }

public:
  explicit Eliminator(DominatorTree &DT) : DT(DT) {}
  unsigned run() { visit(DT.getRootNode()); return Removed; }
};

struct RCEPass : OptionalPassInfoMixin<RCEPass> {
  PreservedAnalyses run(Function &F, FunctionAnalysisManager &AM) {
    unsigned N = Eliminator(AM.getResult<DominatorTreeAnalysis>(F)).run();
    if (N == 0)
      return PreservedAnalyses::all();
    errs() << "rce: " << F.getName() << ": removed " << N << " compare(s)\n";
    PreservedAnalyses PA;
    PA.preserveSet<CFGAnalyses>();      // 只改了比較的使用者，分支與區塊都沒動
    return PA;
  }
};

} // namespace

extern "C" LLVM_ATTRIBUTE_WEAK PassPluginLibraryInfo llvmGetPassPluginInfo() {
  return {LLVM_PLUGIN_API_VERSION, "RCE", "0.1", [](PassBuilder &PB) {
    PB.registerPipelineParsingCallback(
        [](StringRef Name, FunctionPassManager &FPM,
           ArrayRef<PassBuilder::PipelineElement>) {
          if (Name != "rce") return false;
          FPM.addPass(RCEPass());
          return true;
        });
  }};
}
```

`CMakeLists.txt` 與 Ch 9 相同，把 `FirstPass` 全部換成 `RCE`。

**解答說明**

**為什麼用 `getSinglePredecessor`？** 只有一條邊進入 BB 時，要到 BB 就一定走過那條邊，所以邊上的事實在 BB 成立，在 BB 支配的所有區塊也成立。這是「邊支配區塊」的充分條件，不是必要條件。LLVM 有更一般的 `DominatorTree::dominates(BasicBlockEdge, BasicBlock *)`，可以用在延伸挑戰。

**為什麼事實不會過期？** 事實談的是 SSA 值 `%i`、`%n`，定義之後就不再改變，所以不必像 [Ch 7](./07-alias-analysis.md) 那樣擔心有人改寫記憶體。迴圈每繞一圈，phi 會有新的值，但要再次抵達這個區塊，也必須再走一次同一條邊，事實會重新成立。

**這是 [Ch 5](./05-dataflow-analysis.md) 的哪一種分析？** 前向的 must 分析：每條來路都同意，事實才成立。我們沒有用工作列表，因為支配樹已經排除了需要合併的情況。代價是比較弱：兩條來路**都**滿足 `x < 10` 的匯合點，我們學不到任何東西，完整的資料流分析可以。

**poison 安全嗎？** 事實來自一個已經執行的 `br`。條件若是 poison，那裡就已經是立即 UB（[Ch 8](./08-ub-poison-freeze.md)），所以走進來代表比較的運算元都不是 poison。被刪除的比較若帶有 `samesign` 這類會產生 poison 的旗標，把它換成具體的 `true` 只會減少壞行為，方向正確。

**為什麼 `Known` 變成空集合也沒關係？** 兩條事實互相矛盾，代表這個區塊走不到。此時任何答案都對。

**為什麼可以保留 `CFGAnalyses`？** 我們沒有改分支的目的地，也沒有增刪區塊。`br i1 true` 仍有兩個後繼。

</details>

## 執行結果

建置並測試：

```
$ cmake -B build -DLLVM_DIR=$ADVOPT/llvm/lib/cmake/llvm && cmake --build build
$ lit -v test
-- Testing: 1 tests, 1 workers --
PASS: RCE :: rce.ll (1 of 1)

Testing Time: 0.05s

Total Discovered Tests: 1
  Passed: 1 (100.00%)
$ opt -load-pass-plugin=build/RCE.so -passes=rce -disable-output test/rce.ll
rce: same: removed 2 compare(s)
rce: swapped: removed 2 compare(s)
rce: range: removed 2 compare(s)
```

三個負面測試沒有任何訊息，表示沒有動手。

效果（`bash bench/run.sh`，再執行兩個版本各三次）：

```
without  icmp=20   機器碼：條件跳躍=20  ud2=19  text=573 bytes
with     icmp=1    機器碼：條件跳躍=1   ud2=0   text=183 bytes
```

```
without   5.16 ns/call  result=65566400
with      2.84 ns/call  result=65566400
without   5.17 ns/call  result=65566400
with      2.87 ns/call  result=65566400
without   5.28 ns/call  result=65566400
with      2.89 ns/call  result=65566400
```

20 個比較剩 1 個，就是開頭的 `len < 20`。（`get` 展開 20 次卻只有 19 個檢查，因為 `instsimplify` 已經先處理掉第一個。）機器碼從 573 降到 183 位元組，每次呼叫從約 5.2 ns 降到 2.9 ns。條件：WSL2、Ryzen 7 5700G、`llc -O2`，資料全在 L1 快取裡，所有檢查都不會失敗。

這個倍率**不能**直接套用到你的程式。這裡每讀一個位元組就檢查一次，幾乎沒有其他工作，是檢查佔比最高的情況。現代 CPU 能準確預測「永遠不跳」的分支，迴圈裡的其他運算越重，差距就越小。

### 和 LLVM 自己的 pass 比較

```bash
#!/bin/bash
# 別的 pass 各自能刪掉多少比較？
cd "$(dirname "$0")"
for p in no-op-function rce simplifycfg sccp early-cse gvn correlated-propagation constraint-elimination; do
    for f in without.ll ../test/rce.ll; do
        opt -load-pass-plugin=../build/RCE.so -passes="$p" -S $f 2>/dev/null | grep -c '= icmp'
    done | paste -sd' ' | { read a b; printf '%-24s hdr=%-3s tests=%s\n' "$p" "$a" "$b"; }
done
```

數字是剩下的 `icmp` 數，`hdr` 是標頭程式，`tests` 是六個測試函式的總和：

```
no-op-function           hdr=20  tests=17
rce                      hdr=1   tests=11
simplifycfg              hdr=1   tests=16
sccp                     hdr=1   tests=15
early-cse                hdr=20  tests=9
gvn                      hdr=20  tests=9
correlated-propagation   hdr=1   tests=15
constraint-elimination   hdr=1   tests=11
```

- 標頭這種簡單範圍，LLVM 有好幾個 pass 都處理得了。我們沒有發明新東西，而是重做了一次它的核心。
- `rce` 與 `constraint-elimination` 在測試檔上同為 11。後者用線性不等式系統推理，能力遠大於我們，例如能從 `i < n` 與 `n < m` 推出 `i < m`。
- `early-cse` 和 `gvn` 的測試數字比較低，因為它們還會合併重複的比較。它們卻完全處理不了 `hdr`，因為那裡沒有兩個比較是相同的。

## 故意做錯一次

把 `getSinglePredecessor()` 換成「支配樹上的直接支配者」，看起來只是放寬條件。重建後，`@join` 變成：

```llvm
define void @join(i32 %i, i32 %n) {
  %c = icmp ult i32 %i, %n
  br i1 %c, label %in, label %after

in:                                               ; preds = %0
  br label %after

after:                                            ; preds = %in, %0
  call void @use(i1 false)
  ret void
}
```

`after` 是 false 邊的目的地，程式於是認定 `i < n` 必定為假。但從 `in` 走過來時，它明明為真。

如果這個比較是邊界檢查的 `i >= n`，這個 pass 就會在索引合法時誤觸發，或在另一種排列下把必要的檢查刪掉。IR 仍然合法，`-verify-each` 不會抱怨，只有測試或形式驗證抓得到。這就是負面測試比正面測試更重要的原因。

## 測試用例

| 函式 | 已知事實 | 查詢 | 預期 | 測的是什麼 |
|---|---|---|---|---|
| `@same` | `i < n` / `i >= n` | `i < n` | true / false | 兩條邊的述詞相反 |
| `@swapped` | `i < n` | `n >= i`、`n != i` | true、true | 運算元對調、較弱的述詞 |
| `@range` | `x > 3`、`x < 10` | `x < 20`、`x == 0`、`x < 7` | true、false、保留 | 事實取交集 |
| `@join` | 只有一條來路成立 | `i < n` | 保留 | 匯合點 |
| `@both_edges` | 沒有 | `i < n` | 保留 | 重複的邊 |
| `@signedness` | 有號 `i < 10` | 無號 `i < 10` | 保留 | 有號與無號的差別 |

## 延伸挑戰（加分）

- **認得 `and`**：`br (a && b)` 的 true 邊讓兩個條件都成立。小心 [Ch 8](./08-ub-poison-freeze.md) 提過的 `select %a, %b, false` 寫法也要處理。false 邊能學到什麼？
- **更一般的邊支配**：改用 `BasicBlockEdge`，找出目前版本漏掉的例子。
- **加上常數位移**：從 `i < 10` 推出 `i + 1 < 11`。先想清楚 `i + 1` 溢位時會發生什麼事，再決定什麼條件下才合法。這正是許多 JIT 範圍分析漏洞的位置。
- **去掉遞迴**：支配樹很深時，遞迴的 `visit` 可能耗盡堆疊。改成自己管理堆疊的走訪。
- **差分測試**：寫一個腳本隨機產生 `br` 與 `icmp` 的組合，用 `llubi` 或 `lli` 比較 pass 前後的結果。拿上一節的錯誤版本驗證你的腳本抓得到它。

## 自我檢核

- [ ] 不看解答，能不能說明「區塊支配」與「邊支配」的差別，並畫出 `@join`？
- [ ] 為什麼 SSA 讓這個 pass 不必考慮變數被改寫？如果比較的是 `*p`，要多做什麼？
- [ ] 你的實作和參考解答在哪裡不同？各自放棄了什麼？
- [ ] 如果要說服維護者收下這個 pass，除了測試通過，你還會提供哪些證據？
- [ ] 能不能舉出一個你的 pass 刪不掉、但人眼看得出多餘的檢查？

## 延伸閱讀

- **[ABCD: Eliminating Array Bounds Checks on Demand](https://bernsteinbear.com/assets/img/abcd.pdf)** — Rastislav Bodík、Rajiv Gupta、Vivek Sarkar，PLDI 2000
  - **核心貢獻**：在 SSA 上建立不等式圖，按需要查詢某個檢查是否多餘，適合 JIT。
  - **讀哪裡**：問題描述與不等式圖的建構。讀完本練習就具備前提知識。
- **[ConstraintElimination.cpp（23.1.8）](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/llvm/lib/Transforms/Scalar/ConstraintElimination.cpp)** — LLVM 原始碼
  - **讀哪裡**：檔頭註解，再找它如何依支配樹順序加入與移除事實，和我們的 `Facts` 堆疊對照。
- **[LLVM Testing Infrastructure Guide](https://llvm.org/docs/TestingGuide.html)**
  - **讀哪裡**：「Regression tests」與撰寫測試的最佳實務，學上游怎麼組織正面與負面測試。

Part 1 到這裡結束。你能讀 IR、寫 pass、判斷改寫是否合法。接下來進入多數執行時間真正花費的地方：迴圈。

→ [Ch 10 迴圈正規化與 SCEV](./10-loop-canonical-scev.md)
