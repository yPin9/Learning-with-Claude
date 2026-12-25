# Ch 9 — 第一個 LLVM pass

> **目標**：寫出一個真的會改 IR 的 pass plugin，用 `opt` 和 `clang` 載入它，並知道怎麼測試、怎麼判讀它當掉的樣子。

> **環境**：官方 LLVM 23.1.8 x86-64 Linux 執行檔（放在 `~/advopt/llvm`）、CMake 3.22、gcc 11.4。指令都先執行過 `source ~/advopt/env.sh`。LLVM 的 C++ API **不保證**跨大版本相容，本章程式碼針對 23.x。

## 為什麼需要這個？

前幾章一直在用別人寫的 pass。自己寫一個有三種實際用途：

- 驗證想法：「如果把這種模式換掉，有沒有用？」
- 做專案專屬的檢查或插樁，例如記錄每個間接呼叫。
- 看懂 LLVM 原始碼。讀過自己的小 pass 之後，再看 InstCombine 才知道骨架在哪裡。

以前這件事的門檻是要編譯整個 LLVM。現在可以寫成 **pass plugin**：一個共享函式庫，由現成的 `opt` 或 `clang` 載入。我們只編譯自己的一個檔案。

> 本章會用到 use、SSA（[Ch 3](./03-llvm-ir.md)、[Ch 4](./04-cfg-dominance-ssa.md)）以及 `nsw` 與 poison（[Ch 8](./08-ub-poison-freeze.md)）。

## 先建立直覺：工廠裡的一站

把編譯流程想成輸送帶，每個 pass 是一站。工頭（pass manager）把函式一個一個送來。

```
           ┌──────────── FunctionAnalysisManager（公用的檢驗報告櫃）────────────┐
           │   支配樹 @f      mul 數量 @f      迴圈資訊 @f     ...               │
           └───────▲────────────────│───────────────────────────────────────────┘
          查報告，沒有就現做          │  這一站宣布哪些報告還有效
                   │                v
 @f ──> [ 列印 ] ──┴──> [ mul2shl ] ──> PreservedAnalyses ──> [ 列印 ] ──>
```

- **轉換（transform）** 改動產品。
- **分析（analysis）** 只檢查，不改動，結果放進櫃子讓大家共用。
- 改完產品的那一站，必須誠實宣布哪些舊報告還有效。這份聲明就是 `PreservedAnalyses`。

比喻的限制：真實的櫃子不會自己發現報告過期。你說謊，它就把舊報告交給下一站。待會我們會故意這麼做。

> **新舊兩套 pass manager**：LLVM 的最佳化管線使用 new pass manager，pass 是普通類別，靠 `run()` 的簽名被辨識。後端產生機器碼的管線仍用舊的（legacy）。網路上若看到 `struct X : public FunctionPass` 和 `runOnFunction`，那是舊寫法，不能用在 `opt -passes=`。

## 建置：一個檔案的專案

目標是把乘以 2 的冪次換成左移：`mul x, 8` 變成 `shl x, 3`。InstCombine 本來就會做這件事，所以我們隨時能拿它對答案。

目錄長這樣：

```
first-pass/
├── CMakeLists.txt
├── FirstPass.cpp
├── mul.ll              手動試驗用
├── test/               自動測試，後面再加
└── tools/
```

`CMakeLists.txt`：

```cmake
cmake_minimum_required(VERSION 3.20)
project(FirstPass LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

find_package(LLVM REQUIRED CONFIG)
message(STATUS "LLVM ${LLVM_PACKAGE_VERSION}: ${LLVM_DIR}")

add_library(FirstPass MODULE FirstPass.cpp)
target_include_directories(FirstPass SYSTEM PRIVATE ${LLVM_INCLUDE_DIRS})
separate_arguments(LLVM_DEFS NATIVE_COMMAND "${LLVM_DEFINITIONS}")
target_compile_definitions(FirstPass PRIVATE ${LLVM_DEFS})
target_compile_options(FirstPass PRIVATE -Wall -Wextra)
if(NOT LLVM_ENABLE_RTTI)
  target_compile_options(FirstPass PRIVATE -fno-rtti)
endif()
set_target_properties(FirstPass PROPERTIES PREFIX "")
```

幾個不能省的決定：

- **不連結任何 LLVM 函式庫。** plugin 載入到 `opt` 之後，直接使用 `opt` 裡的符號。如果自己再連結一份靜態的 `libLLVMCore.a`，同一個程序裡會有兩份 LLVM 的全域狀態，後果很難除錯。
- **`-fno-rtti`。** 官方執行檔編譯時關掉了 RTTI（C++ 的執行期型別資訊），`llvm-config --has-rtti` 會回答 `NO`。設定不一致時，載入常會因為找不到 `typeinfo` 符號而失敗。
- **`MODULE`**，表示給 `dlopen` 載入的函式庫。

LLVM 另外提供 `add_llvm_pass_plugin` 這個 CMake 函式，適合放在 LLVM 原始碼樹裡的專案。樹外的小專案用上面的寫法，比較看得清楚發生什麼事。

## 完整的 plugin

```cpp
#include "llvm/IR/IRBuilder.h"
#include "llvm/IR/InstIterator.h"
#include "llvm/IR/PassManager.h"
#include "llvm/IR/PatternMatch.h"
#include "llvm/Passes/PassBuilder.h"
#include "llvm/Plugins/PassPlugin.h"
#include "llvm/Support/raw_ostream.h"

using namespace llvm;
using namespace llvm::PatternMatch;

namespace {

// 分析：數一個函式裡有幾個 mul。結果由 FunctionAnalysisManager 快取。
struct MulCountAnalysis : AnalysisInfoMixin<MulCountAnalysis> {
  static AnalysisKey Key;
  struct Result { unsigned Muls = 0; };

  Result run(Function &F, FunctionAnalysisManager &) {
    errs() << "  [computing mul-count for " << F.getName() << "]\n";
    Result R;
    for (Instruction &I : instructions(F))
      R.Muls += I.getOpcode() == Instruction::Mul;
    return R;
  }
};
AnalysisKey MulCountAnalysis::Key;

// 印出分析結果。不改 IR，所以保留全部分析。
struct MulCountPrinter : RequiredPassInfoMixin<MulCountPrinter> {
  PreservedAnalyses run(Function &F, FunctionAnalysisManager &AM) {
    unsigned N = AM.getResult<MulCountAnalysis>(F).Muls;
    errs() << F.getName() << ": " << N << " mul\n";
    return PreservedAnalyses::all();
  }
};

// 轉換：mul X, 2^k  ->  shl X, k
struct Mul2ShlPass : OptionalPassInfoMixin<Mul2ShlPass> {
  bool Lie;                             // 教學用：故意回報「什麼都沒改」
  explicit Mul2ShlPass(bool Lie = false) : Lie(Lie) {}

  PreservedAnalyses run(Function &F, FunctionAnalysisManager &) {
    bool Changed = false;
    for (Instruction &I : make_early_inc_range(instructions(F))) {
      Value *X;
      const APInt *C;
      if (!match(&I, m_c_Mul(m_Value(X), m_Power2(C))))
        continue;

      unsigned K = C->logBase2();
      bool NUW = I.hasNoUnsignedWrap();
      // k = 位元寬 - 1 時 C 是有號最小值，nsw 不能沿用
      bool NSW = I.hasNoSignedWrap() && K + 1 < C->getBitWidth();

      IRBuilder<> B(&I);                // 插入點在 I 之前，並沿用它的 debug location
      Value *New = B.CreateShl(X, ConstantInt::get(I.getType(), K), "", NUW, NSW);
      if (auto *NewI = dyn_cast<Instruction>(New))
        NewI->takeName(&I);             // 可能被摺成常數，所以用 dyn_cast
      I.replaceAllUsesWith(New);
      I.eraseFromParent();
      Changed = true;
    }
    if (!Changed || Lie)
      return PreservedAnalyses::all();
    PreservedAnalyses PA;               // 預設：什麼都不保留
    PA.preserveSet<CFGAnalyses>();      // 我們沒動 CFG，支配樹等仍有效
    return PA;
  }
};

} // namespace

extern "C" LLVM_ATTRIBUTE_WEAK PassPluginLibraryInfo llvmGetPassPluginInfo() {
  return {LLVM_PLUGIN_API_VERSION, "FirstPass", "0.1", [](PassBuilder &PB) {
    PB.registerAnalysisRegistrationCallback([](FunctionAnalysisManager &AM) {
      AM.registerPass([] { return MulCountAnalysis(); });
    });
    PB.registerPipelineParsingCallback(
        [](StringRef Name, FunctionPassManager &FPM,
           ArrayRef<PassBuilder::PipelineElement>) {
          if (Name == "print<mul-count>") { FPM.addPass(MulCountPrinter()); return true; }
          if (Name == "mul2shl")          { FPM.addPass(Mul2ShlPass());     return true; }
          if (Name == "mul2shl-lie")      { FPM.addPass(Mul2ShlPass(true)); return true; }
          return false;
        });
    // clang -O1 以上：在 InstCombine 之類的窺孔最佳化時機插入
    PB.registerPeepholeEPCallback(
        [](FunctionPassManager &FPM, OptimizationLevel) { FPM.addPass(Mul2ShlPass()); });
  }};
}
```

建置與執行：

```bash
cmake -B build -DLLVM_DIR=$ADVOPT/llvm/lib/cmake/llvm
cmake --build build
opt -load-pass-plugin=build/FirstPass.so -passes=mul2shl -S mul.ll
```

設定階段可能印出 `Could NOT find zstd`。官方的 CMake 設定會尋找它，但我們沒有連結需要它的函式庫，不影響建置。

`mul.ll` 是輸入：

```llvm
define i32 @f(i32 %x, i32 %y) {
  %a = mul nsw i32 %x, 8
  %b = mul nuw i32 16, %y
  %c = mul i32 %a, 6
  %d = add i32 %b, %c
  ret i32 %d
}

define i32 @edge(i32 %x) {
  %m = mul nsw i32 %x, -2147483648
  ret i32 %m
}

define i32 @folds() {
  %m = mul i32 3, 8
  ret i32 %m
}

define <4 x i16> @vec(<4 x i16> %v) {
  %m = mul <4 x i16> %v, splat (i16 4)
  ret <4 x i16> %m
}

define i32 @skipped(i32 %x) noinline optnone {
  %m = mul i32 %x, 2
  ret i32 %m
}
```

輸出：

```llvm
define i32 @f(i32 %x, i32 %y) {
  %a = shl nsw i32 %x, 3
  %b = shl nuw i32 %y, 4
  %c = mul i32 %a, 6
  %d = add i32 %b, %c
  ret i32 %d
}

define i32 @edge(i32 %x) {
  %m = shl i32 %x, 31
  ret i32 %m
}

define i32 @folds() {
  ret i32 24
}

define <4 x i16> @vec(<4 x i16> %v) {
  %m = shl <4 x i16> %v, splat (i16 2)
  ret <4 x i16> %m
}

define i32 @skipped(i32 %x) #0 {
  %m = mul i32 %x, 2
  ret i32 %m
}
```

`%c = mul i32 %a, 6` 沒動，因為 6 不是 2 的冪次。最後一個函式也沒動，原因稍後說明。

## 底層機制：逐段拆解

### 找到目標：PatternMatch

`match(&I, m_c_Mul(m_Value(X), m_Power2(C)))` 讀作：「如果 `I` 是乘法，一邊是任意值，另一邊是 2 的冪次常數，就把它們分別存進 `X` 和 `C`。」`m_c_` 的 c 是可交換（commutative），所以 `16 * y` 也對得上。

不用 PatternMatch 也能寫：檢查 opcode、取兩個運算元、各自 `dyn_cast<ConstantInt>`、再試一次對調的順序。向量常數還得另外處理。`@vec` 免費得到支援，就是因為 `m_Power2` 也接受每個元素都相同的向量。

### 產生新指令：IRBuilder

`IRBuilder<> B(&I)` 把插入點設在 `I` **之前**，並沿用它的除錯位置。`CreateShl` 建立指令，也可能直接摺成常數。`@folds` 的 `3 * 8` 就是這樣：回傳的是常數 24，不是指令。所以取名字那行必須用 `dyn_cast<Instruction>`，寫成 `cast` 就錯了。

### 接上線路：RAUW

每個 `Value` 都有一份使用者清單。**`replaceAllUsesWith`**（常簡稱 RAUW）走過這份清單，把所有使用者的運算元改指向新值：

```
之前                      RAUW 之後                 erase 之後
  %a = mul x, 8             %new = shl x, 3           %a = shl x, 3
     ▲        ▲             %a   = mul x, 8              ▲        ▲
     │        │                （沒有使用者）              │        │
  add %a   ret %a           add %new  ret %new         add %a   ret %a
```

SSA 讓這一步很便宜：一個名字只有一個定義，換掉它不必考慮「在哪個位置之後」。

### 旗標：哪些保證可以帶過去

[Ch 8](./08-ub-poison-freeze.md) 的規則是：新指令產生 poison 的情況，不能比舊的多。

- `nuw`（無號不溢位）：`x * 2^k` 溢位的條件，和左移把 1 推出去的條件相同，可以沿用。
- `nsw`：多數情況可以沿用，但 `k` 等於位元寬減 1 時不行。此時常數是有號最小值，`1 * INT_MIN` 沒有溢位，而 `shl nsw 1, 31` 卻是 poison。

用 `llubi` 確認最後這件事：

```
  %m = mul nsw i32 1, -2147483648 => i32 -2147483648
  %s = shl nsw i32 1, 31 => poison
```

這就是 `NSW` 那行多一個條件的原因。拿掉它，程式照樣編得過、多數測試照樣會過，錯誤則會在很久以後才浮現。

### 回報：PreservedAnalyses

- 沒改任何東西：`PreservedAnalyses::all()`。
- 改了，而且不確定影響：`PreservedAnalyses::none()`，永遠安全，代價是分析重算。
- 我們只換指令，沒動區塊和分支，所以保留 `CFGAnalyses` 這一組，支配樹就不必重算。

用 `-debug-pass-manager` 可以看到效果。

```
$ opt -load-pass-plugin=build/FirstPass.so -debug-pass-manager -disable-output \
      -passes='require<domtree>,print<mul-count>,mul2shl,require<domtree>' mul.ll
Running analysis: InnerAnalysisManagerProxy<FunctionAnalysisManager, Module> on [module]
Running pass: RequireAnalysisPass<llvm::DominatorTreeAnalysis, ...> on f (5 instructions)
Running analysis: DominatorTreeAnalysis on f
Running pass: MulCountPrinter on f (5 instructions)
Running analysis: MulCountAnalysis on f
  [computing mul-count for f]
f: 3 mul
Running pass: Mul2ShlPass on f (5 instructions)
Invalidating analysis: MulCountAnalysis on f
Running pass: RequireAnalysisPass<llvm::DominatorTreeAnalysis, ...> on f (5 instructions)
...
```

`MulCountAnalysis` 失效了；第二次要求支配樹時，沒有出現新的 `Running analysis`，直接用快取。

## 說謊會怎樣

`mul2shl-lie` 和正常版做一樣的改動，卻回報「什麼都沒改」。前後各印一次乘法數量：

```
$ opt ... -passes='print<mul-count>,mul2shl,print<mul-count>'
  [computing mul-count for f]
f: 3 mul
  [computing mul-count for f]
f: 1 mul

$ opt ... -passes='print<mul-count>,mul2shl-lie,print<mul-count>'
  [computing mul-count for f]
f: 3 mul
f: 3 mul
```

說謊版的第二次沒有重新計算，答案還是 3，但 IR 裡只剩 1 個乘法。這裡只是印錯數字。如果過期的是支配樹，下一個 pass 就會依據錯誤的事實改程式，造成 miscompile。

不必靠眼睛找，`opt` 有檢查工具：

```
$ opt ... -passes='print<mul-count>,mul2shl-lie' -verify-analysis-invalidation
...
LLVM ERROR: Function @f changed by {anonymous}::Mul2ShlPass without invalidating analyses
```

開發期間請固定加上 `-verify-analysis-invalidation` 和 `-verify-each`。後者在每個 pass 之後檢查 IR 是否合法。

## 邊走邊刪的陷阱

這是寫 pass 最常見的當機原因。把 `make_early_inc_range` 拿掉：

```cpp
    for (BasicBlock &BB : F)
      for (Instruction &I : BB)
        if (Value *New = makeShl(I)) {
          I.replaceAllUsesWith(New);
          I.eraseFromParent();
        }
```

（`makeShl` 是把建立新指令那段包成函式。以下的堆疊輸出省略了位址與檔案路徑。）

```
Stack dump:
0.	Program arguments: opt -load-pass-plugin=build/Traps.so -passes=erase-in-loop -S t.ll
1.	Running pass "function(EraseInLoop)" on module "t.ll"
2.	Running pass "EraseInLoop" on function "f"
 #0 llvm::sys::PrintStackTrace(llvm::raw_ostream&, int) 
 #1 SignalHandler(int, siginfo_t*, void*) Signals.cpp:0:0
 #2 
...
```

`I.eraseFromParent()` 釋放了 `I`，迴圈接著執行 `++`，要從已經釋放的 `I` 讀出下一個節點。這是 use-after-free，所以不保證每次都當，也可能默默走到奇怪的地方。

`make_early_inc_range` 的做法是在執行迴圈本體**之前**就先取得下一個位置。它保護的範圍只有「刪除目前這個」。如果本體會刪除**下一個**指令，它一樣會壞。這時改用兩階段：先收集到 `SmallVector`，走訪結束後再刪除。

另外兩個錯誤也值得看過一次。忘記 RAUW 就刪除：

```
Stack dump:
0.	Program arguments: opt -load-pass-plugin=build/Traps.so -passes=no-rauw -S t.ll
1.	Running pass "verify" on module "t.ll"
 #0 llvm::sys::PrintStackTrace(llvm::raw_ostream&, int) 
 #1 SignalHandler(int, siginfo_t*, void*) Signals.cpp:0:0
 #2 
 #3 llvm::Instruction::getFunction() const 
 #4 (anonymous namespace)::Verifier::visitInstruction(llvm::Instruction&) Verifier.cpp:0:0
...
```

`%b` 還指著已經不存在的 `%a`，驗證器（verifier）檢查到它時當掉。把新指令插在區塊尾端，而不是原指令之前：

```
Instruction does not dominate all uses!
  %1 = shl i32 %x, 3
  %b = add i32 %1, 1
LLVM ERROR: Broken module found, compilation aborted!
```

這次 verifier 給了清楚的訊息：定義沒有支配使用。

> 官方執行檔是關閉斷言（assertion）的 Release 版，`llvm-config --assertion-mode` 會回答 `OFF`。上面兩個當機在開啟斷言的版本會更早停下，並指出違反了哪個條件。認真開發 pass 時，自己編一份開啟 `LLVM_ENABLE_ASSERTIONS` 的 LLVM 很值得。同樣的原因，`STATISTIC` 與 `LLVM_DEBUG` 的輸出在這份執行檔上也看不到。

## 從 clang 載入

`registerPeepholeEPCallback` 把 pass 掛在標準管線的一個**擴充點（extension point）**。之後 clang 會自動執行它：

```
$ clang -O2 -fpass-plugin=build/FirstPass.so -Xclang -fdebug-pass-manager \
        -S use.c -o /dev/null 2>&1 | grep -E 'Mul2Shl|InstCombine'
Running pass: InstCombinePass on area (4 instructions)
Running pass: {anonymous}::Mul2ShlPass on area (4 instructions)
Running pass: InstCombinePass on area (4 instructions)
Running pass: AggressiveInstCombinePass on area (4 instructions)
Running pass: {anonymous}::Mul2ShlPass on area (4 instructions)
Running pass: InstCombinePass on area (4 instructions)
Running pass: InstCombinePass on area (4 instructions)
Running pass: {anonymous}::Mul2ShlPass on area (4 instructions)
Running pass: InstCombinePass on area (4 instructions)
Running pass: {anonymous}::Mul2ShlPass on area (4 instructions)
Running pass: InstCombinePass on area (4 instructions)
Running pass: InstCombinePass on area (4 instructions)
Running pass: InstCombinePass on area (4 instructions)
```

InstCombine 跑在我們前面，所以等輪到我們時，2 的冪次早就被它換掉了。寫新的最佳化時常會遇到這件事：先確認標準管線留給你的 IR 長什麼樣子。

`-O0` 不會觸發這個擴充點。而且 clang 在 `-O0` 產生的函式都帶有 `optnone`，`mul.ll` 的 `@skipped` 模擬的就是這種情況。繼承 `OptionalPassInfoMixin` 的 pass 會被跳過，繼承 `RequiredPassInfoMixin` 的不會。插樁或安全檢查類的 pass 應該選後者，否則會無聲漏掉函式。（這兩個名字是 23.x 文件的寫法，舊教學多半只用 `PassInfoMixin`，再自己定義 `isRequired()`。）

## 自動測試：lit 與 FileCheck

LLVM 的 pass 測試把輸入、指令、預期結果寫在同一個檔案：

```llvm
; RUN: opt -load-pass-plugin=%plugin -passes=mul2shl -S %s | FileCheck %s

define i32 @keeps_flags(i32 %x) {
; CHECK-LABEL: @keeps_flags(
; CHECK-NEXT:    [[A:%.*]] = shl nsw i32 %x, 3
; CHECK-NEXT:    ret i32 [[A]]
  %a = mul nsw i32 %x, 8
  ret i32 %a
}

; k = 31：nsw 必須拿掉
define i32 @sign_bit(i32 %x) {
; CHECK-LABEL: @sign_bit(
; CHECK-NEXT:    [[M:%.*]] = shl i32 %x, 31
; CHECK-NEXT:    ret i32 [[M]]
  %m = mul nsw i32 %x, -2147483648
  ret i32 %m
}

; 不是 2 的冪次：不能動
define i32 @not_pow2(i32 %x) {
; CHECK-LABEL: @not_pow2(
; CHECK-NOT:     shl
; CHECK:         mul i32 %x, 6
  %m = mul i32 %x, 6
  ret i32 %m
}
```

- **lit** 讀 `RUN:` 行並執行它。
- **FileCheck** 讀 `CHECK` 行，依序比對輸出。`CHECK-LABEL` 切出函式範圍，`CHECK-NEXT` 要求緊接在下一行，`CHECK-NOT` 要求不可出現。`[[A:%.*]]` 把符合的文字存成變數 `A`，後面用 `[[A]]` 引用，這樣測試不會綁死暫存器名稱。

### 官方 tarball 沒有這兩個工具

23.1.8 的官方壓縮檔**沒有** `FileCheck` 執行檔，也沒有 lit。它們是 LLVM 自己的測試工具。實際可行的解法：

1. lit 是 Python 套件，用 pip 安裝。
2. FileCheck 只有一個原始檔，而它需要的 `libLLVMFileCheck.a` 在壓縮檔裡。抓同版本的檔案自己編：

```bash
pip install lit
mkdir -p tools
curl -L -o tools/FileCheck.cpp \
  https://raw.githubusercontent.com/llvm/llvm-project/llvmorg-23.1.8/llvm/utils/FileCheck/FileCheck.cpp
g++ -O1 tools/FileCheck.cpp \
  $(llvm-config --cxxflags --ldflags --libs FileCheck Support) \
  -lz -lpthread -ldl -o tools/FileCheck
```

這是一般的獨立程式，所以這次**要**連結 LLVM 函式庫，和 plugin 相反。需要系統有 zlib 的開發檔。

`test/lit.cfg.py`：

```python
import os
import lit.formats

config.name = "FirstPass"
config.test_format = lit.formats.ShTest()
config.suffixes = [".ll"]
root = os.path.dirname(os.path.dirname(__file__))
config.test_exec_root = os.path.join(root, "build", "test")
config.environment["PATH"] = os.path.join(root, "tools") + ":" + os.environ["PATH"]
config.substitutions.append(("%plugin", os.path.join(root, "build", "FirstPass.so")))
```

```
$ lit -v test
-- Testing: 1 tests, 1 workers --
PASS: FirstPass :: mul2shl.ll (1 of 1)

Testing Time: 0.20s

Total Discovered Tests: 1
  Passed: 1 (100.00%)
```

測試必須真的能抓到錯。把 `NSW` 那行的 `K + 1 < C->getBitWidth()` 拿掉，重建後再跑：

```
$ lit -v test
-- Testing: 1 tests, 1 workers --
FAIL: FirstPass :: mul2shl.ll (1 of 1)
...
# | test/mul2shl.ll:14:15: error: CHECK-NEXT: expected string not found in input
# | ; CHECK-NEXT: [[M:%.*]] = shl i32 %x, 31
# |               ^
# | <stdin>:10:2: note: possible intended match here
# |  %m = shl nsw i32 %x, 31
# |  ^
...
Total Discovered Tests: 1
  Failed: 1 (100.00%)
```

它指出第 14 行期待沒有 `nsw` 的 `shl`，實際卻是 `shl nsw`。寫測試時養成習慣：故意弄壞一次，確認它會變紅。

## 對比與取捨

| 方式 | 優點 | 缺點 | 適用 |
|---|---|---|---|
| Pass plugin | 只編一個檔案，可接 clang | 綁定 LLVM 版本 | 學習、研究、專案內工具 |
| 放進 LLVM 原始碼樹 | 能改既有 pass，有完整測試環境 | 要編譯整個 LLVM | 準備貢獻上游 |
| 用腳本改文字 `.ll` | 不必懂 C++ API | 脆弱，沒有分析可用 | 一次性實驗 |
| Clang plugin／AST 工具 | 看得到原始碼結構 | 看不到最佳化後的樣子 | 程式碼風格與 API 檢查 |

## 踩雷集錦

1. **「plugin 應該連結 LLVM 函式庫」**：不該。符號由 `opt` 或 `clang` 提供，重複連結會帶進第二份全域狀態。
2. **「LLVM 23 編的 plugin 給 22 用應該沒差」**：C++ ABI 與類別配置都可能不同。plugin 與載入它的工具必須是同一個版本、同一組建置設定。
3. **「`make_early_inc_range` 之後就能隨便刪」**：只能刪目前這一個。
4. **「`CreateXxx` 回傳的一定是指令」**：可能是摺疊後的常數，也可能是既有的值。
5. **「沒報錯就代表 `PreservedAnalyses` 正確」**：錯誤的聲明平常沒有任何症狀。固定使用 `-verify-analysis-invalidation`。
6. **「網路上的範例可以直接貼」**：標頭檔會搬家。23.x 的 `PassPlugin.h` 在 `llvm/Plugins/`，許多舊文章寫的是 `llvm/Passes/`。`BranchInst` 在 23 已標示棄用，改用 `CondBrInst` 與 `UncondBrInst`。

## 進階：怎麼知道新 pass 是對的

lit 測試只檢查你想得到的輸入。接下來有兩個層次：

- **量變**：拿隨機產生的程式，比較加上 pass 前後的執行結果。這是 [Ch 35](./35-compiler-fuzzing.md) 的差分測試。
- **質變**：對每一次改寫，證明「新程式的行為是舊程式的子集」。Alive2 就在做這件事，見 [Ch 36](./36-translation-validation.md)。

即使是「乘法換左移」這種一行就能說明的規則，也有 `nsw` 這種例外。InstCombine 的維護者要求新增規則附上 Alive2 證明，原因就在這裡。

想看更完整的寫法，直接讀 LLVM 原始碼的 `llvm/lib/Transforms/Scalar/DCE.cpp`。它很短，骨架和本章相同，多了一個工作列表。

## 動手練習

1. 加上 `mul x, 0` → `0` 與 `mul x, 1` → `x` 兩條規則。哪一條需要建立新指令？各補一個 lit 測試。
2. 加入 `udiv x, 2^k` → `lshr x, k`。`udiv` 有一個 `exact` 旗標，查 LangRef 後說明它能不能帶到 `lshr`。
3. 把 `print<mul-count>` 改成印出**每個區塊**的乘法數，並用 `F.getEntryBlock()` 標出入口。

<details>
<summary>練習 1、2 提示</summary>

練習 1：兩條都不必建立新指令。前者 RAUW 成 `Constant::getNullValue(I.getType())`，後者 RAUW 成 `X`。注意 1 是 2 的 0 次方，原本的 pass 會產生 `shl x, 0`，所以這條規則要排在前面。

練習 2：可以。兩者的 `exact` 都表示「被丟掉的位元全是 0」，條件相同。`IRBuilder` 的 `CreateLShr` 最後一個參數就是 `isExact`。有號的 `sdiv` 不能照做：負數除法往 0 捨入，算術右移往負無限大捨入。

</details>

## 本章重點整理

- plugin 是共享函式庫，由 `opt` 或 `clang` 載入並提供符號。
- 改寫三步驟：建立新值、RAUW、刪除舊指令。
- 走訪時刪除要用 `make_early_inc_range` 或兩階段處理。
- `PreservedAnalyses` 是對後續 pass 的承諾，不確定就用 `none()`。
- 官方壓縮檔缺 FileCheck 與 lit，前者自己編，後者用 pip。

## 自我檢核

- [ ] 不看筆記，畫出 RAUW 前後的 use 關係，並說明順序為什麼不能反過來。
- [ ] 你的 pass 新增了一個基本區塊，還能宣稱保留 `CFGAnalyses` 嗎？說錯的話，誰會受害？
- [ ] 為什麼 `x * INT_MIN` 換成左移時要拿掉 `nsw`？
- [ ] 同事的 plugin 在 `-O0` 完全沒執行，你會先查哪兩件事？
- [ ] 什麼時候不該寫 pass，而該改原始碼或用現成的屬性？

## 延伸閱讀

### 官方文件

- **[Writing an LLVM Pass](https://llvm.org/docs/WritingAnLLVMNewPMPass.html)**
  - **讀哪裡**：整篇。它在 LLVM 原始碼樹裡新增 pass，可以和本章的樹外作法對照。
- **[LLVM Programmer's Manual](https://llvm.org/docs/ProgrammersManual.html)**
  - **讀哪裡**：「The isa<>, cast<> and dyn_cast<> templates」與走訪、修改 IR 的段落。寫 pass 時當工具書查。
- **[Using the New Pass Manager](https://llvm.org/docs/NewPassManager.html)**
  - **讀哪裡**：分析的快取與失效、`-passes=` 語法、擴充點。
- **[FileCheck](https://llvm.org/docs/CommandGuide/FileCheck.html)**
  - **讀哪裡**：Tutorial 的前幾節就夠寫多數測試；數值變數等到需要時再看。

### 技術文章與範例

- **[The New Pass Manager](https://blog.llvm.org/posts/2021-03-26-the-new-pass-manager/)** — LLVM Project Blog，2021
  - **學到什麼**：為什麼要重寫 pass manager、舊設計卡在哪裡。讀完本章再看最有感。
- **[llvm-tutor](https://github.com/banach-space/llvm-tutor)** — Andrzej Warzyński
  - **學到什麼**：一系列樹外 plugin 範例，難度遞增。
  - **注意**：先看它支援的 LLVM 版本，再決定要不要直接編。

骨架已經有了，但 `mul2shl` 只看單一指令。下一個練習要用到支配樹，寫一個需要全域事實的 pass。

→ [練習 A 寫一個會改 IR 的 pass](./practice-a-llvm-pass.md)
