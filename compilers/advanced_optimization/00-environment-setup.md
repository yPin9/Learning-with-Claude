# Ch 0 — 環境搭建：LLVM 23、Node 與量測工具

> **目標**：不用 root，在家目錄裝好全課的工具，並用一個腳本證明它們真的能用；同時知道你的機器能量什麼、不能量什麼。

> **環境**：WSL2 上的 Ubuntu 22.04（x86-64），LLVM 23.1.8、Node 26.15.1、Python 3.10、perf 7.4.0。書中輸出來自一台 AMD Ryzen 7 5700G（支援 AVX2，不支援 AVX-512）。原生 x86-64 Linux 的步驟應該相同（未實測）；macOS 與 ARM 不在本課範圍。

## 為什麼需要這個？

編譯器最佳化是一個「版本差一號，輸出就不同」的主題。同一段 C，LLVM 14 和 LLVM 23 產生的 IR 文字格式、pass 名稱、向量化結果都可能不一樣。如果你用系統內建的 clang 對照本書，會先花掉一堆時間懷疑自己，最後才發現是版本問題。

Ubuntu 22.04 內建套件的 clang 是 14 版。下面是在書中這台機器上，**還沒設定環境**時打 `clang` 的結果：

```console
$ clang --version | head -1
Ubuntu clang version 14.0.0-1ubuntu1.1
$ opt --version
bash: line 1: opt: command not found
```

所以第一件事是把版本釘死。取得固定版本 LLVM 的做法有好幾種，我們選官方預編譯的壓縮檔：

| 做法 | 為什麼沒選 |
|---|---|
| `apt install clang` | 版本由發行版決定，Ubuntu 22.04 是 14 |
| [apt.llvm.org](https://apt.llvm.org/) | 要 root，而且同一個大版本會持續更新小版本 |
| Docker | 可行，但多一層隔離，用 `perf` 讀硬體計數器時還要另外開權限 |
| 自己從原始碼編譯 | 最有彈性，但很花時間。LLVM 官方文件估計，完整的 debug 版 LLVM 加 Clang 要 15–20 GB |
| **官方預編譯檔** | 解壓就能用、不需 root、不影響系統。代價是下載檔很大 |

## 先建立直覺

把整套環境想成一個**工具箱資料夾**。所有東西都放進 `~/advopt`，再用一個 `env.sh` 告訴 shell「先到這個箱子裡找工具」。

```
~/advopt/
├── llvm/      clang、opt、llc、llvm-mca、mlir-opt、llvm-bolt ...
├── node/      node（內含 V8，Part 5 的觀察對象）
├── venv/      Python 套件：numpy、islpy、halide、z3、egglog
├── csmith/    隨機 C 程式產生器
├── src/       從原始碼編譯的工具（csmith、yarpgen）
├── perf/      效能量測工具
├── bin/       micromamba，以及指向 perf 的連結
├── mamba/     micromamba 的套件快取
├── dl/        下載暫存，裝完可以清掉
├── work/      你的練習檔案放這裡
└── env.sh     把上面的路徑加進 PATH
```

好處有兩個：不想要時刪掉一個資料夾就乾淨了；沒有 `source env.sh` 的終端機完全不受影響。

## 裝之前：確認底子

### 磁碟空間

裝完後，書中這台機器的實際用量（`du -sh`）約 13.5 GB：`llvm/` 佔 12 GB，`venv/` 718 MB，`perf/` 加 `mamba/` 435 MB，`node/` 233 MB，其餘合計不到 50 MB。

LLVM 的壓縮檔本身是 1.9 GB（2,015,234,364 bytes），解壓時會和解開的內容同時存在。因此安裝當下大約要 16 GB，**請先留 20 GB**：

```bash
df -h ~
```

### 系統基本工具

我們借用系統的 C 函式庫標頭檔、linker 與幾個常見工具。先檢查：

```bash
for t in gcc g++ make cmake git curl xz bzip2 python3; do
    command -v "$t" >/dev/null || echo "缺少 $t"
done
python3 -c 'import ensurepip' || echo "缺少 python3-venv"
```

沒有任何輸出就是齊了。如果有缺，而你**有** root 權限，最快的方法是：

```bash
sudo apt install build-essential cmake git curl xz-utils bzip2 python3-venv
```

書中這台機器原本就有這些套件，所以上面這一行**本段未實測**；套件名稱以你的發行版為準。沒有 root 時，請系統管理者裝，或用步驟 5 的 micromamba 把 `cmake`、`git` 等工具裝到家目錄。

## 逐步安裝

以下步驟請依序執行，每一段都可以整段複製。步驟 1 以外的部分，我們在一個全新的目錄從頭驗證過；步驟 1 的指令和書中環境實際使用的相同。

### 步驟 0：建立目錄

```bash
export ADVOPT="$HOME/advopt"
mkdir -p "$ADVOPT"/{dl,src,bin,work}
cd "$ADVOPT"
```

後面的步驟都用到 `$ADVOPT`。中途換了終端機，要先重跑這一段。

### 步驟 1：LLVM 23.1.8

```bash
cd "$ADVOPT"
curl -fL --retry 3 -o dl/llvm.tar.xz \
  https://github.com/llvm/llvm-project/releases/download/llvmorg-23.1.8/LLVM-23.1.8-Linux-X64.tar.xz
ls -l dl/llvm.tar.xz        # 應為 2015234364 bytes
mkdir -p llvm
tar -xJf dl/llvm.tar.xz -C llvm --strip-components=1
llvm/bin/opt --version | grep version
rm dl/llvm.tar.xz
```

看到 `LLVM version 23.1.8` 就成功了。解壓縮 `.xz` 很吃 CPU，要等幾分鐘，這段時間沒有輸出是正常的。

`-f` 讓 `curl` 遇到 HTTP 錯誤時失敗，而不是把錯誤網頁存成壓縮檔。`--strip-components=1` 去掉壓縮檔裡最外層的資料夾，路徑才會是 `llvm/bin` 而不是 `llvm/LLVM-23.1.8-.../bin`。

### 步驟 2：Node 26.15.1

```bash
cd "$ADVOPT"
curl -fL --retry 3 -o dl/node.tar.xz \
  https://nodejs.org/dist/v26.15.1/node-v26.15.1-linux-x64.tar.xz
curl -fsSL https://nodejs.org/dist/v26.15.1/SHASUMS256.txt \
  | grep ' node-v26.15.1-linux-x64.tar.xz$' \
  | sed 's#node-v.*#dl/node.tar.xz#' | sha256sum -c -
mkdir -p node
tar -xJf dl/node.tar.xz -C node --strip-components=1
node/bin/node -p process.versions.v8
```

輸出：

```
dl/node.tar.xz: OK
14.6.202.34-node.59
```

第二行是這版 Node 內含的 V8 版本。Part 5 會觀察 V8 的 JIT，行為和它的版本綁在一起，所以連 Node 也要釘版本。

### 步驟 3：Python 虛擬環境

```bash
cd "$ADVOPT"
python3 -m venv venv
venv/bin/pip install numpy islpy halide z3-solver egglog ninja cmake
```

書中用的版本：numpy 2.2.6、islpy 2026.2.2、halide 21.0.0、z3-solver 5.5.0.0、egglog 11.4.0、ninja 1.13.2、cmake 4.5.1。

虛擬環境（virtual environment，venv）是一份獨立的 Python 套件目錄。用它是為了不碰系統的 Python。如果日後套件更新造成輸出不同，用 `套件==版本` 裝回這裡列的版本。

### 步驟 4：Csmith 與 YARPGen

這兩個工具會隨機產生合法的 C/C++ 程式，用來找編譯器的 bug。它們沒有現成的執行檔，要自己編譯：

```bash
cd "$ADVOPT"
git clone --depth 1 https://github.com/csmith-project/csmith src/csmith
git clone --depth 1 https://github.com/intel/yarpgen src/yarpgen

cmake -S src/csmith -B src/csmith/build \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$ADVOPT/csmith"
make -C src/csmith/build -j4 install

cmake -S src/yarpgen -B src/yarpgen/build -DCMAKE_BUILD_TYPE=Release
make -C src/yarpgen/build -j4

csmith/bin/csmith --version
```

輸出的第一行應該是 `csmith 2.4.0`。`--depth 1` 會抓當下最新的版本，所以你的 commit 可能不同。書中使用 csmith `b3dc5b0` 與 yarpgen `95bbeab`。`-j4` 是同時跑 4 個編譯工作，記憶體少的機器可以改小。

### 步驟 5：micromamba 與 perf

`perf` 是 Linux 的效能量測工具。Ubuntu 的 `/usr/bin/perf` 其實是一個 shell 腳本，它會依照 kernel 版本去找對應的執行檔。WSL2 用的是 Microsoft 編的 kernel，Ubuntu 的套件庫裡沒有對應版本，於是你會看到：

```console
$ /usr/bin/perf stat true
WARNING: perf not found for kernel 6.18.58.1-microsoft
```

繞過的方法是從 conda-forge 套件庫裝一份獨立的 `perf`。micromamba 是單一執行檔的 conda 套件管理員，不需要 root：

```bash
cd "$ADVOPT"
curl -fsSL https://micro.mamba.pm/api/micromamba/linux-64/latest -o dl/mm.tar.bz2
tar -xjf dl/mm.tar.bz2 -C "$ADVOPT" bin/micromamba

MAMBA_ROOT_PREFIX="$ADVOPT/mamba" bin/micromamba create -y \
  -p "$ADVOPT/perf" -c conda-forge linux-perf
ln -sfn "$ADVOPT/perf/bin/perf" "$ADVOPT/bin/perf"
bin/perf --version
```

```
perf version 7.4.0
```

`MAMBA_ROOT_PREFIX` 指定快取位置，不設的話 micromamba 會用家目錄下的預設位置。後面的章節如果需要額外工具，也用同一招裝到新目錄。

### 步驟 6：env.sh

```bash
cat > "$HOME/advopt/env.sh" <<'EOS'
# 編譯器最佳化課程的工具路徑
export ADVOPT="$HOME/advopt"
export PATH="$ADVOPT/llvm/bin:$ADVOPT/node/bin:$ADVOPT/venv/bin:$ADVOPT/csmith/bin:$ADVOPT/src/yarpgen/build:$ADVOPT/bin:$PATH"
EOS
source ~/advopt/env.sh
```

`<<'EOS'` 的單引號不能省。有單引號時，shell 會把 `$ADVOPT`、`$PATH` 原封不動寫進檔案，等你 `source` 時才展開。

之後**每開一個新終端機，都先執行 `source ~/advopt/env.sh`**。你也可以把它加進 `~/.bashrc`，代價是平常打 `clang` 也會變成 23 版。

最後清掉下載檔：

```bash
rm -f ~/advopt/dl/*
```

## 驗證：不要相信「裝好了」

只檢查 `--version` 不夠。工具可能啟動得了，卻編不出能跑的程式。下面的腳本除了看版本，還會編譯並執行 C 與 C++、檢查 IR、讀硬體計數器。存成 `~/advopt/work/verify.sh`：

```bash
#!/usr/bin/env bash
# verify.sh：逐項檢查工具，並實際編譯、分析、執行一個小程式
source "${1:-$HOME/advopt/env.sh}"
ok=0; bad=0
check() {                       # check 名稱 指令...
    local name=$1; shift
    if out=$("$@" 2>&1); then
        printf 'ok    %-10s %s\n' "$name" "$(head -n 1 <<<"$out")"; ok=$((ok + 1))
    else
        printf 'FAIL  %-10s %s\n' "$name" "$(head -n 1 <<<"$out")"; bad=$((bad + 1))
    fi
}
check clang     clang --version
check opt       sh -c 'opt --version | grep version'
check llvm-mca  sh -c 'llvm-mca --version | grep version'
check mlir-opt  sh -c 'mlir-opt --version | grep version'
check bolt      sh -c 'llvm-bolt --version | grep version'
check node      node -p '"node " + process.version + "  v8 " + process.versions.v8'
check python    python3 -c 'import numpy, islpy, halide, z3, egglog; print("numpy", numpy.__version__, " z3", z3.get_version_string())'
check csmith    csmith --version
check yarpgen   sh -c 'command -v yarpgen'
check perf      perf --version

T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
printf 'int main(void){ int s = 0; for (int i = 1; i <= 100; i++) s += i; return s != 5050; }\n' > "$T/t.c"
printf '#include <vector>\n#include <cstdio>\nint main(){ std::vector<int> v{1,2,3}; std::printf("C++ ok, %%zu elements\\n", v.size()); }\n' > "$T/t.cpp"
check cc-run    sh -c "clang -O2 '$T/t.c' -o '$T/t' && '$T/t' && echo 'compile and run ok'"
check cxx-run   sh -c "clang++ -O2 '$T/t.cpp' -o '$T/tpp' && '$T/tpp'"
check ir        sh -c "clang -O1 -S -emit-llvm -o '$T/t.ll' '$T/t.c' && opt -passes=verify -disable-output '$T/t.ll' && echo 'IR verified'"
check counters  sh -c "perf stat -x, -e instructions:u '$T/t' 2>&1 | grep -E '^[0-9]+,' || { echo 'no hardware counters'; exit 1; }"
echo "通過 $ok 項，失敗 $bad 項"
[ "$bad" -eq 0 ]
```

執行 `bash ~/advopt/work/verify.sh`，書中環境的輸出：

```
ok    clang      clang version 23.1.8 (https://github.com/llvm/llvm-project 8bd1f7f0e77138b8a5a310dd1d74e74510aa32a3)
ok    opt          LLVM version 23.1.8
...
ok    node       node v26.15.1  v8 14.6.202.34-node.59
ok    python     numpy 2.2.6  z3 5.5.0
...
ok    cc-run     compile and run ok
ok    cxx-run    C++ ok, 3 elements
ok    ir         IR verified
ok    counters   112075,,instructions:u,735597,100.00,,
通過 14 項，失敗 0 項
```

只有 `counters` 失敗時，課程大部分內容仍然能做，原因見下面的量測限制。其他項目失敗，請先修好再往下讀。

## 每樣工具在哪裡用到

| 工具 | 用途 | 主要章節 |
|---|---|---|
| `clang` | 把 C/C++ 編成 IR、組語、執行檔 | 全課 |
| `opt` | 對 IR 單獨跑指定的 pass | Ch 3 起 |
| `llvm-mca` | 靜態估計一段組語的吞吐量 | [Ch 2](./02-reading-compiler-output.md) |
| `perf` | 讀硬體計數器、取樣熱點 | [Ch 17](./17-cache-data-layout.md)、[Ch 20](./20-pgo.md)、[Ch 21](./21-bolt-post-link.md) |
| islpy | 用整數集合描述迴圈 | [Ch 13](./13-polyhedral-model.md)、[Ch 14](./14-polyhedral-scheduling.md) |
| `llvm-bolt` | 對連結完的執行檔重排程式碼 | [Ch 21](./21-bolt-post-link.md) |
| egglog | 等價圖與等式飽和 | [Ch 24](./24-egraph.md)、[Ch 25](./25-equality-saturation.md) |
| z3 | 證明兩段程式等價 | [Ch 26](./26-superoptimization.md)、[Ch 36](./36-translation-validation.md) |
| `node` | 觀察真實 JIT 的行為 | Part 5、[Ch 37](./37-jit-vulnerabilities.md) |
| csmith、yarpgen | 編譯器 fuzzing | [Ch 35](./35-compiler-fuzzing.md) |
| `mlir-opt` | 跑 MLIR 的 pass | [Ch 40](./40-mlir-dialects.md)、[Ch 41](./41-progressive-lowering.md) |
| halide | 演算法與排程分離 | [Ch 42](./42-halide-scheduling.md) |

急著開始的話，先做步驟 0、1、5、6，就足夠讀完 Part 0 到 Part 1。

## 底層機制：預編譯的 clang 怎麼找到東西

解壓後的 clang 只是一個放在怪地方的執行檔。它怎麼知道標頭檔、C++ 標準函式庫和 linker 在哪？可以叫它自己說：

```console
$ clang++ -v -c -x c++ /dev/null -o /dev/null 2>&1 | grep -E 'InstalledDir|Selected GCC|^ /'
InstalledDir: /home/user/advopt/llvm/bin
Selected GCC installation: /usr/lib/gcc/x86_64-linux-gnu/12
 /usr/lib/gcc/x86_64-linux-gnu/12/../../../../include/c++/12
 ...
 /home/user/advopt/llvm/lib/clang/23/include
 ...
 /usr/include
```

```
   你打 clang++
        |
        v
   shell 依序掃 PATH ----> ~/advopt/llvm/bin/clang++   （env.sh 把它排在最前面）
        |
        v
   clang driver
        |-- 從自己的位置推算 ----> llvm/lib/clang/23/include   編譯器內建標頭檔
        |-- 掃 /usr/lib/gcc -----> 系統 GCC                    libstdc++ 與啟動檔
        '-- 系統預設路徑 --------> /usr/include                glibc 標頭檔
```

這裡有兩個值得記住的事實：

- clang 用**自己所在的位置**推算內建資源，所以整個資料夾可以搬到任何地方。
- clang 在 Linux 預設**借用系統 GCC** 的 C++ 標準函式庫。這就是為什麼「缺少 g++」會讓 clang++ 編不過 `<vector>`。

## 量測的限制：你的機器能量什麼

這門課常常要比較兩個版本誰快。在相信任何數字以前，先認識這個環境的極限。

### 硬體計數器：先測，不要猜

CPU 內部有一組暫存器會計算週期、指令、分支預測失敗等事件，稱為硬體效能計數器（hardware performance counter）。WSL2 是一台虛擬機，能不能讀到這些計數器，取決於底下的虛擬化層有沒有把它們開放給虛擬機。

很多文章直接寫「WSL2 沒有硬體計數器」。書中這台機器的實測結果相反，它讀得到：

```c
/* cal.c：跑十億圈、每圈 2 條指令的迴圈 */
int main(void) {
    long n = 1000000000;
    __asm__ volatile("1: dec %0\n jne 1b" : "+r"(n));
}
```

```console
$ clang -O2 cal.c -o cal
$ perf stat -e cycles:u,instructions:u,branches:u,branch-misses:u,cache-misses:u ./cal
        2237646956      cycles:u
        2000113900      instructions:u
        1000023896      branches:u
             17119      branch-misses:u
             47795      cache-misses:u
...
```

指令數是 20 億、分支數是 10 億，和程式碼對得起來，所以計數器可信。`:u` 表示只算使用者態。

**你的機器可能不同。** 這和 CPU、Windows 版本、虛擬化設定都有關。`verify.sh` 的 `counters` 那項會告訴你答案。失敗時 `perf stat` 會把事件標成 `<not supported>`，這時本課的 cache miss 之類數字你無法重現，請改用時間來比較。

即使讀得到，也還有兩個限制：

- **沒有分支堆疊取樣**。`perf record -b` 會記錄最近走過的分支，BOLT 最喜歡這種資料。書中環境會失敗，訊息是 `PMU Hardware or event type doesn't support branch stack sampling`。

- **計數器數量有限**。一次要求太多事件時，kernel 會讓它們輪流上場，再按比例推估。輸出右邊出現 `(55.09%)` 這類百分比，就代表該事件只被量了 55% 的時間，數字是估計值。一次量 4 到 5 個比較保險。

### 時間：雜訊比你想的大

下面的程式先量計時器本身的成本，再把**完全相同**的工作量 8 次：

```c
/* noise.c */
#include <stdio.h>
#include <time.h>

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e9 + t.tv_nsec;
}

int main(void) {
    double min_gap = 1e9;                       /* 計時器本身的成本 */
    for (int i = 0; i < 100000; i++) {
        double a = now(), b = now();
        if (b - a < min_gap) min_gap = b - a;
    }
    printf("timer gap: %.0f ns\n", min_gap);

    for (int r = 0; r < 8; r++) {               /* 同一段工作量 8 次 */
        double a = now();
        long n = 100000000;
        __asm__ volatile("1: dec %0\n jne 1b" : "+r"(n) : : "cc");
        printf("%.1f ", (now() - a) / 1e6);
    }
    printf("ms\n");
}
```

在一台同時還有其他工作的機器上：

```
timer gap: 20 ns
86.2 78.6 98.3 67.9 101.0 75.0 71.3 84.2 ms
```

同一份機器碼，最慢和最快差了將近 1.5 倍（101.0 對 67.9）。如果只各量一次，你會「證明」出根本不存在的最佳化。所以全課遵守這幾條：

1. 重複多次，取**最小值或中位數**，不取單次結果。干擾大多只會讓程式變慢，最小值因此較接近程式本身的成本。
2. 被測的工作要遠大於計時器成本。這裡一次計時約 20 ns，只跑 50 ns 的函式不能直接量，要重複很多圈再除。
3. 量測時關掉其他吃 CPU 的程式。
4. 看**相對**差異，而且差異要明顯大於雜訊，才下結論。

## 踩雷集錦

1. **「我打的是 clang，所以就是剛裝的那個」**：沒有 `source env.sh` 的終端機會用系統的 clang 14，而且**不會報錯**，只是輸出和書上不同。對不上時，先跑 `type -a clang`，看第一行是不是 `~/advopt/llvm/bin/clang`。
2. **把練習放在 `/mnt/c` 底下**：那是透過網路協定存取的 Windows 檔案系統。書中環境建立 1000 個空檔案，在 WSL 家目錄花 60–87 ms，在 `/mnt/c` 花 9–15 秒。編譯與解壓縮都請放在 `~/` 底下。
3. **clang++ 找不到 `<vector>`**：看 `clang++ -v` 的 `Selected GCC installation`。clang 會挑版本號最大的 GCC 目錄；如果那個版本只裝了一半、沒有 C++ 標頭檔，就會失敗。把該版本的 `libstdc++-<版本>-dev` 裝齊即可。
4. **`tar` 出現 `Unexpected EOF`**：下載被中斷，壓縮檔不完整。比對檔案大小，不要反覆重試解壓。
5. **「WSL2 一定不能量 cache miss」**：不一定，要實測。反過來，在別人機器上量得到，也不代表你的可以。

## 進階：再往深一層

**為什麼 `dec`／`jne` 每圈要 2 個週期？** 上面的 `cal` 跑 10 億圈，用掉約 22 億個週期。單看指令相依，每圈 1 個週期就夠。是計數器不準，還是 CPU 真的這麼慢？

判斷方法是量一段**你知道答案**的程式，叫校準。把 100 條互相等待的指令排在一起，讓每條都得等上一條：

```c
/* chain.c */
int main(void) {
    long n = 10000000, x = 1;
    __asm__ volatile("1:\n .rept 100\n add %1, %1\n .endr\n dec %0\n jne 1b"
                     : "+r"(n), "+r"(x) : : "cc");
}
```

加法的延遲是 1 週期，1000 萬圈 × 100 條應該是 10 億週期，實測 1,017,774,605。把 `add` 換成延遲 3 週期的 `imul` 並減為 500 萬圈，應該是 15 億，實測 1,513,218,266。計數器是準的，而且機器忙碌時也一樣。

所以 2 個週期是真的，成本在**每圈一次的往回跳躍**。佐證是在迴圈裡塞 4 個 `nop`，每圈仍約 2.1 週期。我們只能說這台機器表現如此，不清楚是微架構、微碼還是虛擬化造成的。Ch 2 會看到它如何影響真實的迴圈。

想更進一步了解量測，可以看 [perf_bench 的統計基礎](../../systems/perf_bench/04-statistical-basics.md) 與 [perf 工具](../../systems/perf_bench/07-perf-tool.md)。

## 動手練習

1. 開一個新終端機，**不要** source `env.sh`，跑 `bash ~/advopt/work/verify.sh /dev/null`。哪些項目失敗？哪些項目通過了，但版本不對？
2. 編譯並執行 `noise.c` 三次，記下最大值與最小值的比例。接著在另一個終端機跑 `yes > /dev/null`，再量一次。
3. 執行 `perf record -e cycles:u ./cal`，然後 `perf report --stdio | head -20`，確認時間幾乎都花在 `main`。

<details>
<summary>練習 1 的提示</summary>

`/dev/null` 是空檔案，`source` 它等於沒有設定任何路徑。`clang` 這一項在有系統 clang 的機器上會顯示 `ok`，但版本是 14。這就是「檢查工具存在」和「檢查版本正確」的差別。你可以改寫 `check clang`，讓它比對 `23.1.8`。

</details>

## 本章重點整理

- 所有工具放在 `~/advopt`，靠 `env.sh` 調整 PATH，不需要 root，也不影響系統。
- 最佳化的輸出和版本綁定，對不上書中結果時先查版本。
- 硬體計數器在 WSL2 上可能可用，要實測；時間量測要重複、取最小值或中位數，並註明條件。

## 自我檢核

- [ ] 不看筆記，說明打 `clang` 之後，shell 和 clang 各自怎麼找到需要的檔案
- [ ] 如果同事的輸出和你不同，你會依序檢查哪三件事？
- [ ] 為什麼量時間常取最小值而不是平均值？在什麼情況下最小值會誤導你？
- [ ] 你的機器能不能讀到硬體計數器？你是怎麼確認的，而不是怎麼聽說的？

## 延伸閱讀

### 論文

- **[Producing Wrong Data Without Doing Anything Obviously Wrong!](https://users.cs.northwestern.edu/~robby/courses/322-2013-spring/mytkowicz-wrong-data.pdf)** — Mytkowicz、Diwan、Hauswirth、Sweeney，ASPLOS（2009）
  - **讀哪裡**：前言與示範量測偏差的實驗圖；統計方法的部分可以之後再讀
  - **學到什麼**：連環境變數的長度、連結順序都能改變量測結果，足以推翻「-O3 比 -O2 快」這類結論
  - **前提知識**：知道編譯、連結、stack 是什麼

### 官方文件

- **[perf wiki](https://perfwiki.github.io/main/)**
  - **讀哪裡**：Tutorial 中介紹事件與 `perf stat` 的部分
  - **學到什麼**：事件名稱、多工（multiplexing）與比例推估的意思
  - **前提知識**：本章的 `perf stat` 範例
### 部落格

- **[perf Examples](https://www.brendangregg.com/perf.html)** — Brendan Gregg
  - **讀哪裡**：One-Liners 與 CPU Statistics
  - **學到什麼**：從「有 perf」到「知道該打什麼指令」
  - **前提知識**：本章的 `perf stat` 與 `perf record`

工具備妥了。接下來先看全貌：編譯器到底被允許做什麼、又做不到什麼。

→ [Ch 1 最佳化全貌：編譯器能做和不能做的事](./01-optimization-overview.md)
