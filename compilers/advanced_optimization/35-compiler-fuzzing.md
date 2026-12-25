# Ch 35 — 編譯器 fuzzing：Csmith、YARPGen、EMI

> **目標**：能架起一套差分測試，用 Csmith、YARPGen 與 EMI 測試編譯器；說得出如何保證測資沒有 UB，並能把「不一致」分類成編譯器 bug、程式問題或環境問題。

> **環境**：clang 23.1.8、gcc 11.4、csmith 2.4.0（b3dc5b0）、yarpgen 2.0（95bbeab），WSL2 Ubuntu 22.04，Ryzen 7 5700G。執行時同機有其他工作，時間只供估計規模。

## 為什麼需要這個？

[Ch 34](./34-miscompile-anatomy.md) 的 miscompile 是別人回報、我們拿來解剖的。它當初怎麼被找到？issue 上寫得很清楚：測資由 fuzzer 產生。

一般程式的 fuzzing 看的是有沒有當掉。編譯器多一個難題：**它安靜地產生錯誤程式碼時，不會當掉**。你餵它一支隨機程式，它輸出一個執行檔，看起來一切正常。你怎麼知道執行檔是錯的？需要有人告訴你正確答案。

這就是**測試神諭（test oracle）**問題。早期做法是人工寫好程式和預期輸出，也就是測試集。GCC 與 LLVM 都有很大的測試集，但它們只包含人想得到的情況。

Yang 等人在 2011 年用隨機產生的 C 程式測試了 11 個編譯器，三年裡回報超過 325 個 bug。論文的說法是：每一個測過的編譯器都曾經當掉，也都曾經對合法輸入安靜地產生錯誤程式碼。

## 先建立直覺：同一份考卷發給很多人

你手上有一題，不知道答案。你把它發給六個學生：

```
                  隨機程式 P
        /      /      |      \       \
    gcc -O0  gcc -O2 clang -O0 clang -O2 clang -O3
       |       |       |        |        |
      1234    1234    1234     1234     9999
                                          ^
                              至少這個人和別人不一樣
```

不需要知道正確答案，只要**有人不一樣**，就一定有人錯。這叫**差分測試（differential testing）**，McKeeman 在 1998 年用它測試 C 編譯器並讓這個名稱流傳開來。

這個做法成立有兩個條件：

1. **題目只有一個正確答案**。程式有 UB，或依賴實作定義的行為（例如函式參數的求值順序），每個人答不同都算對。
2. **不會全班一起錯**。所有編譯器共享同一個錯誤時看不出來。所以要混用不同的編譯器，不能只比較同一個編譯器的不同等級。

## 第一輪：Csmith

Csmith 隨機產生 C 程式。它的程式沒有輸入，執行完後把所有全域變數算成一個 CRC 印出來。比對一行 checksum，就等於比對整個程式狀態。

### 底層機制：怎麼保證沒有 UB？

隨機拼湊 C 程式，幾乎必然會溢位、除以 0、越界。Csmith 用兩種方法避開：

**產生時分析**。產生器一邊寫程式，一邊追蹤每個指標可能指向哪裡、哪些變數已初始化。不安全的寫法直接不產生。

**執行期包裝**。算術無法全部在產生時算清楚，所以每個運算包一層安全函式。這是 `safe_math.h` 裡 32 位元有號加法的本體（巨集名稱已展開整理）：

```c
return
    (((si1>0) && (si2>0) && (si1 > (INT32_MAX-si2))) ||
     ((si1<0) && (si2<0) && (si1 < (INT32_MIN-si2)))) ?
    (UNDEFINED(si1)) :
    (si1 + si2);
```

會溢位就回傳 `si1`，不會溢位才相加。結果是完全定義好的。

代價也在這裡。產生的程式到處都是比較和選擇，迴圈裡滿是函式呼叫，向量化和很多算術規則根本認不出熟悉的樣子。**避免 UB 的方法會限制你能測到的最佳化**，後面會親眼看到這件事。

### 差分腳本

```bash
#!/bin/bash
# 用法：diff.sh <生成器 csmith|yarpgen> <種子>
# 每個種子一個目錄；結論寫進 verdict 檔
gen=$1 seed=$2
d=runs/$gen-$seed; mkdir -p "$d"; cd "$d" || exit 1
case $gen in
  csmith)
    csmith --seed "$seed" --no-packed-struct > t.c || { echo gen-fail > verdict; exit; }
    src="t.c"; inc="-I$ADVOPT/csmith/include" ;;
  yarpgen)
    yarpgen -s "$seed" --std=c --max-array-dims=3 -o . > gen.log 2>&1 || { echo gen-fail > verdict; exit; }
    src="driver.c func.c"; inc="" ;;
esac
ref=""
for cfg in "gcc -O0" "gcc -O2" "clang -O0" "clang -O1" "clang -O2" "clang -O3 -mavx2"; do
    name=$(echo "$cfg" | tr -d ' =')
    if ! timeout 120 $cfg -w $inc $src -o "$name" 2> "$name.err"; then
        echo "compile-fail: $cfg" > verdict; exit       # 編譯器當掉或逾時
    fi
    timeout 10 "./$name" > "$name.out" 2>&1; rc=$?
    [ $rc = 124 ] && { echo timeout > verdict; exit; }  # 程式跑不完，不算
    sum="$rc $(md5sum < "$name.out")"
    [ -z "$ref" ] && ref=$sum
    [ "$sum" != "$ref" ] && { echo "MISMATCH: $cfg" > verdict; exit; }
    rm -f "$name"
done
echo same > verdict
```

腳本把結果分成五類，不是只有「一樣」和「不一樣」。大量執行時，分類才是主要工作。

跑之前，先確認這套工具**抓得到已知的 bug**。把 Ch 34 的 `mulh.c` 假裝成產生器的輸出交給它：

```
$ cat runs/csmith-0/verdict
MISMATCH: clang -O1
```

沒做這一步，之後看到「全部一致」時，你無法分辨是編譯器沒錯，還是腳本壞了。

### 結果

```
$ seq 1 200 | xargs -P4 -I{} ./diff.sh csmith {}
$ cat runs/csmith-*/verdict | sort | uniq -c
    175 same
     25 timeout
```

200 支程式、最多各 6 種編譯，花了約 7 分半。**沒有發現任何不一致。**

這是預期中的結果。Csmith 從 2011 年起就在全世界的機器上測 GCC 與 LLVM，容易找到的早就修掉了。兩百支程式遠遠不夠。

25 個 `timeout` 需要解釋嗎？要。其中一支（種子 15）我們用 `gcc -O0` 給了 60 秒仍然跑不完。Csmith 不保證程式會終止，所以逾時本身不是證據。只有「甲跑得完，乙跑不完」才值得看。

## 第二輪：YARPGen

YARPGen 走另一條路。它在產生時就知道每個變數的**值**，邊產生邊計算，因此可以精確知道哪個運算會溢位，並只在需要時改寫。產出的程式沒有滿地的安全檢查，更像真的迴圈。2.x 版專門針對迴圈最佳化設計。

第一次跑 40 個種子，得到這個：

```
     10 compile-fail: gcc -O0
     30 same
```

十個編譯失敗！先別高興，看錯誤訊息：

```
driver.c:(.text+0x1066): relocation truncated to fit: R_X86_64_PC32 against symbol `arr_29' ...
collect2: error: ld returned 1 exit status
```

這是連結器在抱怨。隨機產生的多維陣列加起來超過 2 GB，而 x86-64 預設的 small code model 用 32 位元相對位移存取全域變數，構不到。這是**測資超出環境限制**，不是 bug。

用 `--max-array-dims=3` 限制維度後重跑，全部正常：

```
$ seq 1 40 | xargs -P4 -I{} ./diff.sh yarpgen {}
$ cat runs/yarpgen-*/verdict | sort | uniq -c
     40 same
```

同樣**沒有發現不一致**。

## 第三輪：EMI

Csmith 和 YARPGen 都從零產生。**EMI（Equivalence Modulo Inputs）**由 Le、Afshari、Su 在 2014 年提出，改用現成的程式。

想法是這樣的：拿程式 P 和一組輸入 I 執行一次，記錄哪些行沒有執行到。把那些行隨便刪掉，得到 Q。對輸入 I 而言，P 和 Q 的輸出**必定相同**，因為刪掉的本來就沒跑。

```
    P                          Q（刪掉沒執行到的行）
    if (x > 100) {             if (x > 100) {
        y = g();   ← 0 次          ;
    }                          }
    use(y);                    use(y);

    對執行時的 x，輸出相同。但編譯器不知道 x 是多少，
    它必須替兩份程式做不同的別名、範圍、CFG 分析。
```

神諭不再需要第二個編譯器：同一個編譯器對 P 和 Q 給出不同結果，它就錯了。

下面是最小版本。它用 gcov 量覆蓋率，把沒執行到的單行敘述換成空敘述 `;`，藉此保住 `if` 和 `for` 的結構：

```python
"""最小 EMI：把這組輸入沒執行到的敘述隨機清空，輸出必須不變。
用法：python3 emi.py <csmith 產生的 t.c> <變體數> <種子>"""
import os
import random
import re
import subprocess
import sys
import tempfile

SRC, N, SEED = os.path.abspath(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
INC = "-I" + os.environ["ADVOPT"] + "/csmith/include"
CFGS = [["gcc", "-O2"], ["clang", "-O1"], ["clang", "-O2"], ["clang", "-O3"]]
os.chdir(tempfile.mkdtemp(prefix="emi-"))


def sh(cmd, timeout=120):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def output(src, cfg):
    r = sh([*cfg, "-w", INC, src, "-o", "a.out"])
    if r.returncode:
        return "compile-fail\n" + r.stderr
    r = sh(["./a.out"], 10)
    return f"rc={r.returncode} {r.stdout}"


# 1. 量覆蓋率：gcov 用 ##### 標記執行次數為 0 的行
sh(["gcc", "-O0", "-w", "--coverage", INC, SRC, "-o", "cov"])
want = f"rc={sh(['./cov'], 10).returncode} " + sh(["./cov"], 10).stdout
sh(["gcov", "cov-t.gcda"])
dead = set()
for row in open("t.c.gcov", errors="replace"):
    count, line = row.split(":")[:2]
    if count.strip() == "#####":
        dead.add(int(line))

# 2. 只挑「單行、以指定或呼叫開頭」的敘述，換成空敘述 ; 以保住 if/for 的結構
lines = open(SRC).read().split("\n")
stmt = re.compile(r"^\s*(\(\*+)?[glp]_\d+[^{}]*;\s*$")
cand = [n for n in sorted(dead) if stmt.match(lines[n - 1])]
print(f"沒執行到的行 {len(dead)}，可清空的敘述 {len(cand)}")

# 3. 產生變體，和原程式的輸出比
rng, bad = random.Random(SEED), 0
for k in range(N if cand else 0):
    kill = {n for n in cand if rng.random() < 0.5}
    out = [";" if i + 1 in kill else s for i, s in enumerate(lines)]
    open("v.c", "w").write("\n".join(out))
    for cfg in CFGS:
        got = output("v.c", cfg)
        if got != want:
            bad += 1
            keep = f"bad-{k}.c"
            os.replace("v.c", keep)
            print(f"變體 {k} 在 {' '.join(cfg)} 不一致：{os.getcwd()}/{keep}")
            break
print(f"{N} 個變體 x {len(CFGS)} 組編譯，{bad} 個不一致")
```

拿前面 Csmith 產生的程式當種子：

```
$ python3 emi.py runs/csmith-12/t.c 10 12
沒執行到的行 585，可清空的敘述 105
10 個變體 x 4 組編譯，0 個不一致
```

種子 11 到 18 扣掉一個逾時的，共 7 支程式。其中種子 18 沒有可清空的敘述，實際產生變體的是 6 支，60 個變體，**沒有不一致**。

EMI 的長處是可以用**真實專案**當種子，保留人類寫程式的習慣。原論文 11 個月內得到 147 個確認的 bug，多數是 miscompile。

## 三輪都沒找到，然後呢？

我們知道 23.1.8 有 bug，Ch 34 才重現了兩個。為什麼一個都沒碰到？

因為這兩個產生器都**寫不出觸發它的程式**。Csmith 2.4.0 和 YARPGen 都不會產生 `_BitInt(24)`。測再多種子也沒用。

所以我們自己寫一個小型產生器，只做一件事：在各種寬度的 `_BitInt` 上，組合算術與位元計數。

```python
"""針對 _BitInt 與位元計數內建函式的小型產生器。
用法：python3 bitfuzz.py <程式數> <種子> [biased]"""
import collections
import random
import subprocess
import sys

COUNT, SEED = int(sys.argv[1]), int(sys.argv[2])
FUNCS = 40                      # 一個檔案放 40 個函式，攤平編譯成本
#            算術 位移 數零 最低位 位寬減1 選擇
WEIGHTS = [2, 1, 3, 3, 4, 1] if "biased" in sys.argv else [2, 1, 1, 1, 1, 1]


def expr(rng, n, depth):
    """回傳型別為 u（unsigned _BitInt(n)）的運算式，保證沒有 UB。"""
    if depth == 0:
        return rng.choice(["x", "y", f"(u){rng.choice([0, 1, n - 1, n, 2**(n-1), 2**n - 1])}"])
    sub = lambda: expr(rng, n, depth - 1)
    kind = rng.choices(range(6), WEIGHTS)[0]
    if kind == 0:
        return f"(u)({sub()} {rng.choice('+-*&|^')} {sub()})"
    if kind == 1:               # 位移量 >= n 是 UB，用 % 擋掉
        return f"(u)({sub()} {rng.choice(['<<', '>>'])} ({sub()} % {n}))"
    if kind == 2:               # clzg/ctzg 對 0 是 UB，用三元運算擋掉
        return f"count_{rng.choice(['lz', 'tz'])}({sub()})"
    if kind == 3:               # 常見慣用法：只留最低的 1
        return f"lowbit({sub()})"
    if kind == 4:
        return f"(u)({sub()} {rng.choice('+-^')} (u){n - 1})"
    return f"(u)({sub()} {rng.choice(['<', '==', '>='])} {sub()} ? {sub()} : {sub()})"


def program(rng):
    n = rng.choice([7, 8, 13, 16, 24, 32, 33, 48, 64])
    vals = [0, 1, 2, n - 1, 1 << (n // 2), 1 << (n - 1), 2**n - 1] + \
        [rng.getrandbits(n) for _ in range(5)]
    out = [f"""#include <stdio.h>
typedef unsigned _BitInt({n}) u;
static inline u lowbit(u v) {{ return v & (u)-v; }}
static inline u count_lz(u v) {{ return v ? (u)__builtin_clzg(v) : (u)0; }}
static inline u count_tz(u v) {{ return v ? (u)__builtin_ctzg(v) : (u)0; }}
static const u in[] = {{{', '.join(f'(u){v}ull' for v in vals)}}};"""]
    for i in range(FUNCS):
        out.append(f"__attribute__((noinline)) u f{i}(u x, u y) "
                   f"{{ return {expr(rng, n, 3)}; }}")
    out.append(f"""int main(void) {{
  u (*f[])(u, u) = {{{', '.join(f'f{i}' for i in range(FUNCS))}}};
  for (int i = 0; i < {FUNCS}; i++) {{
    unsigned long long h = 0;
    for (int a = 0; a < {len(vals)}; a++) for (int b = 0; b < {len(vals)}; b++)
      h = h * 31 + (unsigned long long)f[i](in[a], in[b]);
    printf("f%d %llx\\n", i, h);
  }}
}}""")
    return n, "\n".join(out)


def run(opt):
    r = subprocess.run(["clang", opt, "-w", "t.c", "-o", "t"], capture_output=True, text=True)
    if r.returncode:
        sys.exit("編譯失敗：\n" + r.stderr[:2000])
    return subprocess.run(["./t"], capture_output=True, text=True).stdout.split("\n")


rng, bad, by_width = random.Random(SEED), 0, collections.Counter()
for k in range(COUNT):
    n, text = program(rng)
    open("t.c", "w").write(text)
    for i, (a, b) in enumerate(zip(run("-O0"), run("-O2"))):
        if a != b:
            bad += 1
            by_width[n] += 1
            body = next(s for s in text.split("\n") if f" f{i}(" in s)
            if bad <= 3:
                print(f"程式 {k}，寬度 {n}：{body[body.index('return'):-2]}")
print(f"{COUNT * FUNCS} 個函式，{bad} 個在 -O0 與 -O2 間不一致，寬度分布 {dict(by_width)}")
```

設計上有三個決定：

- **每個可能的 UB 都有對應的防護**。位移量取餘數；`__builtin_clzg(0)` 是 UB，用三元運算擋掉；全部用無號型別。
- **寬度刻意包含 7、13、24、33、48**。它們都不是 2 的冪，最佳化器的作者最容易忘記。
- **常數從 `n-1`、`n`、全 1 這類邊界值挑**。均勻抽 48 位元的數，永遠抽不到 47。

先讓各種運算的機率接近平均：

```
$ python3 bitfuzz.py 100 1
程式 98，寬度 7：return (u)(count_lz(lowbit(y)) ^ (u)6);
4000 個函式，1 個在 -O0 與 -O2 間不一致，寬度分布 {7: 1}
```

不到一分鐘，找到一個。接著提高慣用寫法的權重：

```
$ python3 bitfuzz.py 100 1 biased
程式 56，寬度 33：return (u)(count_lz(lowbit(y)) ^ (u)32);
程式 63，寬度 48：return (u)(count_tz(lowbit(x)) ^ (u)47);
程式 83，寬度 48：return (u)(count_tz(lowbit(x)) ^ (u)47);
4000 個函式，5 個在 -O0 與 -O2 間不一致，寬度分布 {33: 1, 48: 3, 7: 1}
```

用種子 2 跑 300 支程式（12000 個函式），得到 16 個不一致。逐一看過，全部是同一種形狀：對「只有一個 1 的數」做 `ctlz` 或 `cttz`，再 XOR 位寬減 1。

這就是 Ch 34 的 [#233232](https://github.com/llvm/llvm-project/issues/233232)，連 `cttz` 那個方向也找到了。說清楚我們的成果：**這是重新發現一個已知、已修正的 bug，不是新發現**。而且我們先知道 bug 長什麼樣子，才挑了這些運算。它證明的是方法有效，以及**產生器的詞彙決定了你能找到什麼**。

## 分類：16 個不一致，1 個 bug

大規模 fuzzing 的瓶頸是人。一個錯誤可能一晚觸發幾千次。分類的常用順序是：

```
不一致
  │
  ├─ 1. 測資有 UB 或不確定？        sanitizer、llubi、換種子重跑
  │        └─ 有 → 修產生器
  ├─ 2. 環境問題？                  逾時、記憶體、連結限制、-Wpsabi
  │        └─ 是 → 調整參數
  ├─ 3. 已知問題？                  opt-bisect-limit 找出 pass，
  │        │                        縮小後比對形狀，搜尋 issue
  │        └─ 是 → 歸到同一群
  └─ 4. 新的 → 縮小、寫報告
```

當機類比較容易：用 assertion 訊息或堆疊前幾層當作群組鍵。Miscompile 沒有訊息，通常用「bisect 指到的 pass，加上最小範例的形狀」分群。這正是[練習 E](./practice-e-find-miscompile.md) 會自動化的部分。

有個實用技巧：一個 bug 確認後，在產生器裡**暫時避開它的觸發條件**。否則常見的錯會一直蓋住罕見的錯。

## 覆蓋率能告訴你什麼？

一般 fuzzing 用程式碼覆蓋率引導方向。對編譯器，這個指標比想像中弱。

Csmith 論文做過實驗：在 GCC 與 LLVM 原有的測試集上再加 1 萬支隨機程式，行、函式、分支覆蓋率幾乎沒有增加。作者直接稱之為 negative result。但同一套工具明明找到了幾百個 bug。

原因可以從 Ch 34 的案例看出來。那一行 `if` 早就被 32 位元的測試覆蓋了。沒被覆蓋的是**那一行加上「位寬不是 2 的冪」這個狀態**。行覆蓋率看不見狀態的組合。

比較有用的是針對領域定義的指標，例如「每條改寫規則觸發過幾次」、「每個 pass 對這支程式有沒有做出改變」。覆蓋率適合回答「哪裡**完全沒**測到」，不適合回答「測夠了沒有」。

## 對比與取捨

| 方法 | 種子 | 神諭 | 強項 | 弱項 |
|---|---|---|---|---|
| Csmith | 從零產生 | 編譯器互比 | 指標、結構、控制流 | 安全包裝遮住算術規則 |
| YARPGen | 從零產生，追蹤實際值 | 編譯器互比 | 迴圈、算術，程式較自然 | 語言子集較小 |
| EMI | 現有程式 | 變體互比 | 保留真實程式的樣貌，不需第二個編譯器 | 需要沒執行到的程式碼 |
| 自寫小產生器 | 你指定的詞彙 | -O0 對 -O2 | 能鎖定新功能 | 只找得到你想得到的方向 |
| [Alive2](./36-translation-validation.md) | 任何 IR | SMT solver | 涵蓋所有輸入 | 只看 IR，迴圈有界 |

為什麼不直接對編譯器做位元組層級的變異，像 AFL 對圖檔那樣？亂改 C 原始碼，絕大多數候選過不了語法分析，測到的是前端的錯誤處理。要碰到最佳化器，測資必須是語法正確、型別正確、沒有 UB 的程式，所以需要懂語言的產生器。

## 踩雷集錦

1. **「輸出不同，找到 bug 了」**：先懷疑測資。自寫產生器的早期「發現」多半是產生器自己漏了一種 UB。
2. **「跑一晚沒發現，編譯器沒問題」**：也可能是產生器寫不出那種程式。先確認工具能抓到一個已知的 bug。
3. **「只比 -O0 和 -O2 就夠」**：兩者共用前端與大部分後端，共同的錯會漏掉。能加入另一家編譯器就加。
4. **「覆蓋率不再上升，可以停了」**：Csmith 的經驗是，覆蓋率幾乎不動時仍然持續找到 bug。
5. **「迴避 UB 沒有代價」**：每一層安全包裝都會改變最佳化器看到的樣子。要讓多種迴避策略並存。

## 進階：縮小測資時，UB 會跑回來

產生器保證原始程式沒有 UB。但縮小工具會刪東西：刪掉初始化，就讀到未初始化的變數；刪掉安全包裝，就溢位。

[C-Reduce](https://github.com/csmith-project/creduce) 的做法是在判定腳本裡加入 UB 檢查，例如要求候選通過 sanitizer 與編譯器警告，不合格就不算「重現」。Ch 34 的 `interesting.sh` 用 `llubi` 做了同樣的事。

另一個方向是只在 IR 上 fuzz。LLVM 專案附有直接變異 IR 的工具，搭配 Alive2 當神諭，就不必擔心前端，也不必執行程式。代價是有些 IR 在實務上永遠不會由前端產生，維護者可能不認為需要優先處理。

## 動手練習

1. 把 `bitfuzz.py` 的寬度清單改成只有 8、16、32、64，跑 300 支程式。先預測結果，再解釋。
2. 把 `count_lz` 裡的三元運算拿掉，直接呼叫 `__builtin_clzg(v)`。會多出很多不一致，用 `-fsanitize=undefined` 確認它們的性質。
3. 在 `bitfuzz.py` 避開已知 bug：不產生「數零之後 XOR `n-1`」的組合。再用不同種子跑一輪，記錄你的結果，包括「沒有發現」。

<details>
<summary>第 1 題的提示</summary>

這些寬度都是 2 的冪，`n - 1` 的二進位全是 1，這條規則成立。我們用 `300 1 biased` 跑出 12000 個函式、0 個不一致。如果你換種子後看到不一致，那是另一個問題，值得追下去。

</details>

## 本章重點整理

- 差分測試用「彼此不一致」代替「知道答案」，前提是測資只有一個正確答案。
- Csmith 靠安全包裝避開 UB，YARPGen 靠追蹤實際值，EMI 靠只改沒執行到的部分。
- 找不到 bug 時，先檢查工具能不能抓到已知的 bug，再問產生器寫不寫得出觸發條件。
- 分類是 fuzzing 的主要成本；16 次不一致可能只有 1 個根因。

## 自我檢核

- [ ] 不看筆記，說明 EMI 的變體為什麼必定和原程式輸出相同。哪一種變異會破壞這個保證？
- [ ] 有人給你一份「fuzzer 找到 500 個 miscompile」的報告，你會先問哪三個問題？
- [ ] 為什麼 Csmith 的安全包裝會讓某些最佳化測不到？舉一個具體的規則。
- [ ] 用 Ch 34 的 bug 解釋：為什麼行覆蓋率 100% 仍然不夠？
- [ ] 如果要測試你自己寫的小語言編譯器，你會選哪一種方法開始？為什麼？

## 延伸閱讀

### 論文

- **[Finding and Understanding Bugs in C Compilers](https://users.cs.utah.edu/~regehr/papers/pldi11-preprint.pdf)** — Yang、Chen、Eide、Regehr，PLDI（2011）
  - **核心貢獻**：Csmith 的設計，以及三年測試的量化結果。
  - **讀哪裡**：第 2 節講如何避開 UB；第 3.5 節是覆蓋率的負面結果；測試 CompCert 的段落說明了驗證與測試如何互補。
  - **前提**：會 C，知道什麼是 UB。
- **[Compiler Validation via Equivalence Modulo Inputs](https://web.cs.ucdavis.edu/~su/publications/emi.pdf)** — Le、Afshari、Su，PLDI（2014）
  - **核心貢獻**：提出 EMI，用刪除未執行程式碼產生等價變體。
  - **讀哪裡**：第 1、2 節與其中的兩個實例；形式定義可以快速看過。
- **[Random Testing for C and C++ Compilers with YARPGen](https://users.cs.utah.edu/~regehr/yarpgen-oopsla20.pdf)** — Livinskii、Babokin、Regehr，OOPSLA（2020）
  - **核心貢獻**：不靠大量執行期檢查就避開 UB，並用「generation policies」調整程式分布，提高觸發最佳化的機率。
  - **讀哪裡**：第 3.1 節（UB 迴避）與第 3.3 節（generation policies），後者和本章調整 `WEIGHTS` 是同一個想法。迴圈版本見同作者的 [PLDI 2023 論文](https://users.cs.utah.edu/~regehr/pldi23.pdf)。

### 工具

- **[YARPGen](https://github.com/intel/yarpgen)** — Intel
  - **讀哪裡**：README 與 `bugs.rst`。後者列出它找到的 bug 編號，挑幾個 LLVM 的來讀，可以看到真實 miscompile 的樣子。
  - **前提**：Ch 34 的流程。

Fuzzing 找得到錯，但永遠證明不了沒有錯。下一章換成證明：對一條規則，一次檢查所有輸入。

→ [Ch 36 — Translation validation 與 Alive2](./36-translation-validation.md)
