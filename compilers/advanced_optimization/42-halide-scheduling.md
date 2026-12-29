# Ch 42 — 演算法與排程分離：Halide

> **目標**：能用 Halide 把「算什麼」和「怎麼算」分開寫；看得懂 `compute_root`、`compute_at`、`store_root`、`tile`、`vectorize`、`parallel` 各自產生什麼迴圈；能用實測說明為什麼某個排程比較快，並把它和 polyhedral、MLIR transform dialect 放在同一張地圖上。

> **環境**：Halide 21.0.0（Python 套件 `halide`，已裝在課程 venv），Python 3.10，WSL2 Ubuntu 22.04、Ryzen 7 5700G（8 核 16 執行緒、AVX2、每核 32 KB L1d 與 512 KB L2、共用 16 MB L3）。先執行 `source ~/advopt/env.sh`。

## 為什麼需要這個？

影像處理的程式通常是一串小運算：模糊、銳化、降噪、色調映射，每一步讀前一步的輸出。寫成最直白的樣子很短，但慢；調到快的樣子，迴圈被切塊、融合、向量化、平行化，全部攪在一起，已經看不出原本在算什麼。

更糟的是，調校結果和機器綁死。換一顆 CPU，最佳的切法就不同，而你得**重寫演算法**，順便重新引入邊界 bug。

Halide（MIT 的 Ragan-Kelley 等人，2012 年發表於 SIGGRAPH，2013 年發表編譯器細節於 PLDI）的主張是：把程式拆成兩份。

- **演算法（algorithm）**：每個像素的值是什麼。沒有迴圈、沒有陣列、沒有順序。
- **排程（schedule）**：什麼時候算、存在哪、用什麼順序、幾個一起算。

核心保證是：**改排程不會改變結果**，只會改變速度與記憶體用量。所以你可以大膽亂試，不怕弄壞。（浮點數有些細節，留到後面談。）

## 先建立直覺

想像你要做 1000 份三明治，每份要用「前處理過的生菜」。演算法是「一份三明治 = 麵包 + 處理過的生菜」。排程是在問：

- **先把全部生菜處理好，堆在桌上，再組裝**：每片只處理一次，但桌上堆滿，拿第一片時它已經在桌子另一頭了。
- **每做一份才現場處理需要的生菜**：桌上乾淨，但若相鄰三明治共用同一片，就會重複處理。
- **處理一小批、組裝一小批**：折衷。

這三者的張力在 Halide 論文裡有正式名稱：

```
                 locality（資料還在 cache 裡就用掉）
                          /\
                         /  \
                        /    \
                       /______\
   parallelism（能同時做）    redundant work（不要重算）

              通常只能同時照顧好其中兩個
```

比喻的限制：三明治可以吃，像素可以重算任意多次而結果不變。Halide 的函式沒有副作用，這是它能自由選擇「存起來」或「重算」的前提。

> 如果你對 tiling 與 fusion 還不熟，先回看 [Ch 12](./12-loop-transformations.md)；cache 的部分在 [Ch 17](./17-cache-data-layout.md)。

## 演算法：3×3 box blur

拆成水平與垂直兩段，每段取三個像素平均。完整程式存成 `blur.py`：

```python
import sys, time
import numpy as np, halide as hl

W, H = 4096, 3072
rng = np.random.default_rng(1)
src = rng.integers(0, 4096, size=(H + 2, W + 2), dtype=np.uint16)   # 每邊多一格，讓 blur 不越界

def pipeline(sched):
    inp = hl.Buffer(src)
    x, y, xi, yi = hl.Var("x"), hl.Var("y"), hl.Var("xi"), hl.Var("yi")
    bx, by = hl.Func("blur_x"), hl.Func("blur_y")
    # 演算法：只說每一點的值是什麼。+1 是因為輸入多了一圈邊
    bx[x, y] = (inp[x, y] + inp[x + 1, y] + inp[x + 2, y]) / 3
    by[x, y] = (bx[x, y] + bx[x, y + 1] + bx[x, y + 2]) / 3
    # 排程：只說怎麼算
    if sched == "inline":
        pass
    elif sched == "root":
        bx.compute_root()
    elif sched == "slide":
        bx.store_root().compute_at(by, y)
    elif sched == "root_vec":
        bx.compute_root().vectorize(x, 16); by.vectorize(x, 16)
    elif sched == "slide_vec":
        bx.store_root().compute_at(by, y).vectorize(x, 16); by.vectorize(x, 16)
    elif sched == "inline_vec":
        by.vectorize(x, 16)
    elif sched == "tile":
        by.tile(x, y, xi, yi, 256, 32).vectorize(xi, 16)
        bx.compute_at(by, x).vectorize(x, 16)
    elif sched == "tile_par":
        by.tile(x, y, xi, yi, 256, 32).vectorize(xi, 16).parallel(y)
        bx.compute_at(by, x).vectorize(x, 16)
    elif sched == "strip_par":
        by.split(y, y, yi, 32).vectorize(x, 16).parallel(y)
        bx.store_at(by, y).compute_at(by, yi).vectorize(x, 16)
    else:
        raise SystemExit("unknown schedule " + sched)
    return by

NAMES = ["inline", "root", "slide", "inline_vec", "root_vec", "slide_vec", "tile", "tile_par", "strip_par"]

def reference():
    s = src
    bx = (s[:, :-2] + s[:, 1:-1] + s[:, 2:]) // 3        # 最大 3*4095，uint16 裝得下
    return (bx[:-2] + bx[1:-1] + bx[2:]) // 3

if __name__ == "__main__":
    names, reps = (sys.argv[1:2] or NAMES), int((sys.argv + [0, 15])[2] or 15) if len(sys.argv) > 2 else 15
    ref = reference()
    for name in names:
        f = pipeline(name); f.compile_jit()
        out = hl.Buffer(hl.UInt(16), [W, H])
        best = 1e9
        for _ in range(reps):
            t = time.perf_counter(); f.realize(out); best = min(best, time.perf_counter() - t)
        same = np.array_equal(np.asarray(out), ref)
        print(f"{name:11s} {best * 1e3:7.2f} ms  {'same' if same else 'DIFFERENT'}")
```

先只看 `pipeline` 裡的兩行演算法。`bx[x, y] = ...` **不是賦值**，它定義一個函式：對任何 `(x, y)`，值是右邊這個式子。沒有說要算哪些 `(x, y)`，也沒有說存不存。真正要算的範圍從輸出尺寸反推：要輸出 4096×3072 的 `by`，就需要 4096×3074 的 `bx`，也就需要 4098×3074 的輸入。這叫**邊界推論（bounds inference）**，你不寫迴圈邊界，也就不會寫錯。

輸入值小於 4096，三個相加最大 12285，`uint16` 裝得下，不會溢位。

## 排程：同一個演算法的四種迴圈

Halide 可以把排程印成迴圈巢，用 `print_loop_nest()`。存成 `nest.py`：

```python
import sys
from blur import pipeline
for n in sys.argv[1:]:
    print("---", n, flush=True); pipeline(n).print_loop_nest()
```

### 1. inline：什麼都不說

```
produce blur_y:
  for y:
    for x:
      blur_y(...) = ...
```

`blur_x` 消失了，它的式子被代入 `blur_y`。不佔記憶體，但每個輸出像素要重算 3 個 `blur_x`；相鄰的列用到同一個 `blur_x` 時也再算一次。

### 2. `compute_root`：先全部算完

```
produce blur_x:
  for y:
    for x:
      blur_x(...) = ...
consume blur_x:
  produce blur_y:
    for y:
      for x:
        blur_y(...) = ...
```

不重算，但中間結果有 4096 × 3074 × 2 bytes ≈ 25 MB，比 16 MB 的 L3 還大。等 `blur_y` 要讀時，前面的早就被擠出 cache。

### 3. `store_root().compute_at(by, y)`：滑動窗口

```
store blur_x:
  produce blur_y:
    for y.:
      produce blur_x:
        for x:
          blur_x(...) = ...
      consume blur_x:
        for x:
          blur_y(...) = ...
```

兩個指令回答兩個不同的問題：

- `compute_at(by, y)`：**在哪一層迴圈裡算？** 在 `by` 的每一列之前。
- `store_root()`：**存的空間在哪一層配置？** 在最外層，跨列保留。

因為儲存跨列存在，Halide 知道上一列已經算過兩列 `blur_x`，這次只補一列新的。它還會推論出同時活著的只有少數幾列，於是把 25 MB 的緩衝區折成環狀的幾列。不重算、又留在 cache 裡；代價是每一列依賴前一列留下的東西，`y` 迴圈不能平行。

### 4. tile + vectorize + parallel

```
produce blur_y:
  parallel y.y:
    for x.x:
      produce blur_x:
        for y:
          for x.x in [0, 15]:
            vectorized x.v3 in [0, 15]:
              blur_x(...) = ...
      consume blur_x:
        for y.yi in [0, 31]:
          for x.xi.xi in [0, 15]:
            vectorized x.xi.v2 in [0, 15]:
              blur_y(...) = ...
```

輸出切成 256×32 的小塊，每塊自己算需要的 `blur_x`。塊與塊之間沒有依賴，可以平行；代價是相鄰的塊在邊界重算。高 32 的塊需要 34 列 `blur_x`，多算 2/32 ≈ 6%。用一點重算換平行度與區域性，正是三角形的取捨。

`[0, 15]` 出現兩次、意義不同：外面那個是 256 ÷ 16 = 16 次迭代，裡面那個是一次處理 16 個 `uint16`，剛好填滿 256 位元的 `ymm`。

## 底層機制：排程怎麼變成程式？

```
演算法 (Func 定義)                排程 (compute_at、tile...)
        \                          /
         v                        v
   1. 產生迴圈巢：每個 Func 依排程放到指定的迴圈層
   2. 邊界推論：從輸出往回推，每個 Func 要算多大
   3. 滑動窗口與儲存折疊：找出可以重用的列，把緩衝區變成環狀
   4. 向量化、展開、平行化
   5. 交給 LLVM 產生機器碼
```

這和前面學的編譯器有一個根本差異：C 編譯器拿到的是**已經有順序**的程式，要先證明「改順序沒關係」（[Ch 11](./11-dependence-analysis.md)）。Halide 的演算法**本來就沒有順序**，只有「誰需要誰」。迴圈是從依賴關係生出來的，所以不必做相依性分析，邊界也由推論保證正確。

代價是表達能力：Halide 適合規則網格上的運算。它有 `RDom` 處理歸約與有順序的更新，但遍歷鏈結串列、任意圖結構就不是它的工作。

## 實測

```bash
python3 blur.py
```

```
inline        39.37 ms  same
root          26.33 ms  same
slide         24.01 ms  same
inline_vec     7.34 ms  same
root_vec      12.13 ms  same
slide_vec      7.71 ms  same
tile           9.14 ms  same
tile_par       6.71 ms  same
strip_par     11.74 ms  same
```

`same` 表示輸出和獨立的 NumPy 版逐元素相同，九種排程都一樣。這就是「排程不影響結果」的實際意義。

量測時同一台機器上有其他工作，平行版特別受影響：另一次執行裡 `tile_par` 是 3.76 ms、`strip_par` 是 4.18 ms。**兩次之間差距不到兩倍的排序，不要當真。** 穩定的結論有兩個：向量化帶來最大的一步；純量版裡 `inline` 最慢。

也有出乎意料的地方：`inline_vec` 重算三倍，卻是單執行緒最快的一群。為什麼？

### 用硬體計數器回答「為什麼」

`perf stat` 會把 Python 啟動、產生輸入、JIT 編譯都算進去。解法是同一個排程跑 10 次與 110 次，兩者相減，剩下純粹 100 張影像的成本。存成 `perf.sh`：

```bash
# 用兩次不同重複次數相減，扣掉 Python 啟動、產生輸入與 JIT 編譯的成本
EV=instructions:u,cycles:u,cache-misses:u,L1-dcache-load-misses:u
count() { perf stat -x, -e $EV python3 blur.py "$1" "$2" 2>&1 >/dev/null | cut -d, -f1 | tr '\n' ' '; }
echo "schedule    instr/px  cycles/px  cache-miss/kpx  L1d-miss/kpx"
for s in "$@"; do
  echo "$s $(count $s 10) $(count $s 110)" | awk '{ p = 100 * 4096 * 3072;
    printf "%-11s %8.2f %10.2f %15.1f %13.1f\n", $1, ($6-$2)/p, ($7-$3)/p, 1000*($8-$4)/p, 1000*($9-$5)/p }'
done
```

```bash
bash perf.sh inline root slide inline_vec root_vec slide_vec tile
```

```
schedule    instr/px  cycles/px  cache-miss/kpx  L1d-miss/kpx
inline         25.97      12.21             7.1         128.4
root           20.00       7.63             3.9         182.2
slide          20.01       7.45             5.4         198.6
inline_vec      1.20       1.28             2.2         115.2
root_vec        1.23       4.66            18.2         167.3
slide_vec       0.91       1.49             0.1         165.7
tile            1.34       3.84            45.2         154.7
```

（`px` 是每像素，`kpx` 是每千像素，只算使用者態。`cache-misses` 對應哪個 PMU 事件由核心與 CPU 決定，適合同機比較，不適合跨機比較。別的機器或虛擬環境不一定有硬體計數器。）

讀法：

- **純量版被指令數主導。** `inline` 每像素 26 道指令，比另外兩個多三成，因為在重算。三者的 `cache-miss` 都很少，區域性還不是問題。
- **向量化後，瓶頸換人。** `root_vec` 和 `inline_vec` 每像素指令數幾乎一樣（1.23 對 1.20），週期卻是 3.6 倍。算得夠快之後，25 MB 中間緩衝區的寫出再讀回就成了主角，`cache-miss` 也多 8 倍。
- **`slide_vec` 的指令最少、`cache-miss` 幾乎為零**，符合滑動窗口的設計目標。
- **`inline_vec` 沒有中間緩衝區**，重算只是幾道向量加法，完全在暫存器裡。這個 blur 太便宜，重算不痛。
- **`tile` 在這裡沒有幫助。** 滑動窗口只保留幾列（每列 8 KB），本來就放得進 cache，切塊只多了成本。`tile` 的 `cache-miss` 反而最高，這點我們沒有追到確定的原因。

所以「tiling 一定比較快」是錯的。Tiling 解決的是「工作集放不下」，不是咒語。換成更長的管線或更貴的中間運算，結論會不同；這就是需要能快速換排程的理由。

## 失敗的樣子

### 不合法的排程會被擋下

`compute_at` 指到一個不存在的迴圈（`bad.py`）：

```python
import halide as hl
x, y = hl.Var("x"), hl.Var("y")
f, g = hl.Func("f"), hl.Func("g")
f[x, y] = x + y
g[x, y] = f[x, y] + f[x, y + 1]
f.compute_at(g, hl.Var("z"))
try: g.realize([8, 8])
except hl.HalideError as e: print(type(e).__name__, e)
```

```
HalideError Error: Func "f" is computed at the following invalid location:
  f.compute_at(g, z);
Legal locations for this function are:
  f.compute_root();
  f.compute_at(g, Var::outermost());
  f.compute_at(g, y);
  f.compute_at(g, x);
"f" is used in the following places:
 for g.s0.y:
  for g.s0.x:
   g uses f
   g uses f
```

錯誤訊息把合法選項列出來。注意保護範圍：Halide 擋得住「算不出正確答案」的排程，擋不住「很慢」的排程。

### 保證有邊界

「排程不改變結果」成立的前提：

- **整數溢位**：無號型別溢位是環繞的，順序不影響。但運算式本身溢位（例如把輸入改成滿 16 位元）就是演算法錯，換排程救不了。
- **浮點歸約**：預設不會隨意重排加法。若你用 `atomic()` 或明確宣告可結合來平行化浮點加總，結果可能隨排程有微小差異，這和 [Ch 15](./15-loop-vectorization-vplan.md) 談的 `-ffast-math` 是同一件事。
- **外部函式與不安全的指示**：呼叫有副作用的外部函式、或用 `allow_race_conditions()`，保證就由你負責。

## 三種排程方法的對照

我們在這門課遇到三次「把怎麼算抽出來」：

| | Polyhedral（[Ch 13](./13-polyhedral-model.md)–[14](./14-polyhedral-scheduling.md)） | Halide | MLIR transform（[Ch 41](./41-progressive-lowering.md)） |
|---|---|---|---|
| 輸入 | 已有順序的仿射迴圈 | 沒有順序的函式定義 | 帶 region 的 IR，如 `linalg` |
| 排程怎麼表示 | 整數集合上的仿射映射 | 一串方法呼叫 | 另一份 IR，用 handle 指對象 |
| 誰決定排程 | 整數規劃自動求 | 人，或 autoscheduler | 人、腳本或搜尋器 |
| 合法性 | 用相依關係證明 | 由構造與邊界推論保證 | 各個轉換自行檢查 |
| 能否選擇重算 | 傳統形式不行，每個語句實例執行一次 | 可以，這是核心能力 | 取決於使用的轉換，如 fusion |
| 限制 | 迴圈邊界與索引須為仿射 | 規則網格為主 | 需要有對應的轉換可用 |

最值得記的一列是「重算」。Polyhedral 的排程是替每個語句實例安排一個時間；Halide 則允許同一個值算好幾次來換平行度。`tile_par` 的邊界重算在 Halide 裡是一行，在傳統仿射排程裡得另外擴充模型。

三者不是競爭關係。Halide 的想法直接影響了後來的 TVM 等機器學習編譯器，linalg 加 transform 也延續同一個分離原則。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| 手寫 C + intrinsics | 完全控制 | 換排程等於重寫，邊界易錯 | 少數極熱的核心 |
| C 編譯器自動最佳化 | 零成本 | 不會替你做跨階段的 tiling 與融合 | 一般程式 |
| Halide + 手動排程 | 快速實驗、結果不變 | 要學排程語言，仍需懂硬體 | 影像、陣列管線 |
| Halide + autoscheduler | 不用自己想 | 成本模型可能猜錯，仍要驗證 | 管線很長、排程空間太大 |

## 踩雷集錦

1. **「`bx[x, y] = ...` 會執行運算」**：它只是定義。沒有 `realize` 就什麼都不會發生。
2. **「中間函式預設會存起來」**：預設是 inline。管線長的時候，重算次數會逐級相乘，忘記排程的 5 級 3×3 濾波可能慢得離譜。
3. **「`compute_at` 就會有滑動窗口」**：還要讓儲存活在更外層（`store_at` / `store_root`）。只有 `compute_at` 時，每次迭代都是新的緩衝區。
4. **「`parallel` 加越多越好」**：平行化最外層的粗粒度迴圈。另外，`store_root` 的滑動窗口不能直接對 `y` 平行化：Halide 會拒絕，錯誤訊息是 `stored outside the parallel/vectorized/gpu_block loop ... This is a potential race condition`。要先切成條，像進階節的 `strip_par`。
5. **「第一次呼叫的時間就是執行時間」**：JIT 編譯也算在裡面。先 `compile_jit()`，再量第二次以後。
6. **「大家都說 tiling 好，加上就對了」**：看上面的表。先用計數器確認瓶頸是記憶體，再決定。

## 進階：再往深一層

**把平行和滑動窗口合起來。** `strip_par` 把影像切成 32 列一條，條與條平行，條內用滑動窗口：

```
produce blur_y:
  parallel y.y:
    store blur_x:
      for y.yi. in [-2, 31]:
        produce blur_x:
          for x.x:
            vectorized x.v5 in [0, 15]:
              blur_x(...) = ...
        consume blur_x:
          ...
```

`yi` 從 −2 開始，是條首的暖機：先多算兩列把窗口填滿。平行度、區域性、少量重算，三角形的三邊都照顧到一部分。

**自動排程。** 排程空間是離散且巨大的。2019 年 Adams 等人用束搜尋加上學習來的成本模型自動產生排程。這和 [Ch 26 Superoptimization](./26-superoptimization.md) 的搜尋、[Ch 27 MLGO](./27-mlgo.md) 的學習是同一組工具：定義搜尋空間、定義成本、找好解。Halide 的優勢是空間裡**每一點都正確**，搜尋器不必擔心語意。

這個性質值得帶走：設計最佳化系統時，先讓「不正確的選項」根本無法表達，再去談自動化。

## 動手練習

1. 在 `blur.py` 加一個排程：`bx.compute_at(by, y).vectorize(x, 16)`，**不加** `store_root`。先預測指令數會接近誰，再用 `perf.sh` 驗證。
2. 把 blur 接成 5 級（每級讀前一級），比較全部 inline 與全部 `compute_root`。重算幾倍？
3. 掃描 tile 大小（寬 64–1024、高 8–128），畫出時間。你的機器上有明顯的最佳區嗎？
4. 把輸入改成 `0..65535`，確認九種排程仍彼此一致，但和「先轉 32 位元再算」的 NumPy 版不同。說明這是哪一邊的錯。

## 本章重點整理

- 演算法說「是什麼」，排程說「怎麼算」；改排程只影響速度與記憶體。
- 排程的取捨是三角形：區域性、平行度、重算。
- `compute_at` 管計算位置，`store_at` 管儲存位置，兩者之差產生滑動窗口。
- 瓶頸會移動：純量時看指令數，向量化後看記憶體。用計數器確認，不要用猜的。
- Halide 用「演算法沒有順序」換掉相依性分析，代價是只適合規則網格。

## 自我檢核

- [ ] 不看筆記，畫出 `compute_root` 與滑動窗口的迴圈巢
- [ ] 用自己的話解釋：`root_vec` 和 `inline_vec` 指令數相近，為什麼差這麼多？
- [ ] 說出一個 `inline` 是最佳選擇的情境，和一個它是災難的情境
- [ ] 如果有人問「Halide 和 polyhedral 差在哪」，你會先講哪一個差異？
- [ ] 你手上有沒有一段程式，演算法和最佳化已經攪在一起？拆開後排程會是什麼？

## 延伸閱讀

### 論文

- **[Halide: A Language and Compiler for Optimizing Parallelism, Locality, and Recomputation in Image Processing Pipelines](https://people.csail.mit.edu/jrk/halide-pldi13.pdf)** — Ragan-Kelley 等，PLDI（2013）
  - **讀哪裡**：前三節（blur 的各種排程與取捨空間），以及編譯流程一節；早期 autotuner 可略讀
  - **學到什麼**：本章三角形的完整論證，以及滑動窗口、儲存折疊的做法
  - **前提知識**：Ch 12 的 tiling 與 fusion
- **[Decoupling Algorithms from Schedules for Easy Optimization of Image Processing Pipelines](https://people.csail.mit.edu/jrk/halide12/)** — Ragan-Kelley 等，SIGGRAPH（2012）
  - **讀哪裡**：引言與 blur 的對照程式
  - **學到什麼**：這個想法最初的動機，以及和手寫最佳化程式的比較
  - **前提知識**：本章即可
- **[Learning to Optimize Halide with Tree Search and Random Programs](https://halide-lang.org/papers/autoscheduler2019.html)** — Adams 等，SIGGRAPH（2019）
  - **讀哪裡**：排程空間的定義與成本模型
  - **學到什麼**：怎麼把排程選擇變成搜尋問題
  - **前提知識**：本章，加上 Ch 27 的成本模型概念

### 官方文件

- **[Halide 教學 Lesson 5](https://halide-lang.org/docs/tutorial/lesson_05_scheduling_1.html)** 與 **[Lesson 8](https://halide-lang.org/docs/tutorial/lesson_08_scheduling_2.html)**
  - **讀哪裡**：Lesson 5 談單一函式的排程，Lesson 8 談多級管線；兩課都有對應的 C 迴圈可對照
  - **學到什麼**：每個排程指令等價的迴圈，以及 `store_at` 與 `compute_at` 的各種組合
  - **前提知識**：能讀 C++；API 與本章的 Python 版名稱幾乎相同

到這裡，課程的每一塊都出現過了：IR、分析、改寫、搜尋、投機、驗證。最後把它們組成一個會動的東西。

→ [Final Project：小語言的最佳化 JIT](./final-project-optimizing-jit.md)
