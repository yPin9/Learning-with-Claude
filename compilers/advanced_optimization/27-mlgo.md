# Ch 27 — 用機器學習做最佳化決策：MLGO

> **目標**：理解編譯器的哪些決策適合交給學習來的政策，知道 LLVM 的 MLGO 如何把模型接進 inliner 與暫存器配置，並親手用真正的 clang 當環境，訓練一個小型 inlining 政策，看清楚它學到什麼、沒學到什麼。

> **環境**：LLVM 23.1.8、Python 3.10、NumPy，WSL2 Ubuntu 22.04。先 `source ~/advopt/env.sh`。不需要 GPU，也不需要 TensorFlow。

## 為什麼需要這個？

[Ch 18](./18-inlining-cost-model.md) 裡的 inliner 靠一串數字做決定：門檻 225、每條指令 5 分、單一區塊加成 50%。這些數字是人調出來的，背後沒有定理。

[Ch 26](./26-superoptimization.md) 的超最佳化用搜尋取代規則，前提是問題夠小，而且能檢查答案。Inlining 沒有這種條件：一個模組有幾百個呼叫點，每個決定會改變後面決定的條件，好壞要等編譯完才知道。

這種「連續做很多決定、最後才結算」的問題，正是**強化學習（reinforcement learning, RL）** 處理的形狀。Google 在 2021 年發表 **MLGO**，把 LLVM 裡的手寫啟發式換成訓練出來的模型。論文報告 inlining-for-size 相對於 `-Oz` 最多縮小 7%。LLVM 的文件目前列出兩個整合點：以縮小體積為目標的 inlining，和以速度為目標的暫存器配置驅逐（eviction）。

## 先建立直覺

一個老師傅憑經驗決定每塊木料怎麼切。換成學習的做法是：

```
                ┌────────────── 編譯一個模組 ──────────────┐
 呼叫點 1       │  特徵 ──► 政策 ──► inline？ ──► IR 改變   │
 呼叫點 2       │  特徵 ──► 政策 ──► inline？ ──► IR 改變   │
   ...          │  ...                                     │
 呼叫點 n       │  特徵 ──► 政策 ──► inline？              │
                └──────────────────┬───────────────────────┘
                                   ▼
                     最後的 .text 大小 ──► reward
                                   │
                        調整政策，再編譯一次
```

名詞對照：

| RL 術語 | 在這裡是什麼 |
|---|---|
| 狀態（state） | 呼叫點的特徵：被呼叫者多大、有幾個使用者、有幾個常數參數 |
| 動作（action） | inline 或不 inline |
| 政策（policy） | 從特徵算出動作的函式 |
| 獎勵（reward） | 省下多少位元組 |

比喻的限制：老師傅切壞了木料會報廢，但編譯器的政策**不可能把程式弄錯**。這一點是整個設計的基礎。

## 核心概念：正確性與政策分離

「能不能 inline」和「該不該 inline」是兩個問題。前者關係到正確性，由人寫的程式碼判斷；後者只影響好壞，才交給模型。

```
呼叫點 ──► 合法嗎？(遞迴限制、屬性、不相容的目標特性)
             ├─ 一定不行 / 一定要（always_inline）──► 不問模型
             └─ 可以，看你 ──► 模型 ──► inline / 不 inline
```

因此模型可以很笨、可以被餵到沒看過的輸入，最壞的結果是程式變大或變慢。這讓「把神經網路放進編譯器」成為可以接受的工程決定。相反地，讓模型直接產生最佳化後的程式碼就沒有這種保障，需要另外驗證，例如 [Ch 36](./36-translation-validation.md) 的方法。

哪些決策適合交給模型？

1. 任何選擇都合法。
2. 選擇很多，彼此影響。
3. 結果量得出來，最好沒有雜訊。

第三點解釋了 MLGO 為什麼從**大小**開始：`.text` 的位元組數每次都一樣，量一次就夠。執行速度要在安靜的機器上重複量很多次，訓練成本高得多。

## 底層機制：LLVM 怎麼接上模型

### 特徵

讓 clang 把特徵清單印出來（方法稍後說明），23.1.8 送出 39 個 `int64` 欄位，最後一個 `inlining_default` 是內建啟發式的答案，不是真的特徵。其餘大致分三類：

| 類別 | 例子 |
|---|---|
| 成本模型的細項 | `sroa_savings`、`call_penalty`、`switch_penalty`、`cost_estimate` |
| 函式的形狀 | `callee_basic_block_count`、`caller_basic_block_count`、`callee_users` |
| 呼叫圖的位置 | `callsite_height`、`node_count`、`edge_count` |

內建啟發式只看第一類加總後的單一分數；模型可以看到每個細項，也看得到「整個模組現在多大」。

### 三種模式

同一個 advisor 背後可以接不同的執行器：

| 模式 | 模型在哪 | 用途 |
|---|---|---|
| release | 訓練好的模型先編譯成原生程式碼（AOT），連進 clang | 正式使用 |
| development | 執行時用 TFLite 載入，可輸出訓練紀錄 | 訓練 |
| interactive | 編譯器透過具名管線詢問外部程式 | 研究、實驗 |

用官方發佈的 binary 試前兩種：

```
$ clang -Oz -mllvm -enable-ml-inliner=release -c lapi.bc -o /dev/null
error: Could not setup Inlining Advisor for the requested mode and/or options
1 error generated.
$ clang -O2 -mllvm -regalloc-enable-advisor=release -c lapi.bc -o /dev/null
error: Requested regalloc eviction advisor analysis could not be created. Using default
1 error generated.
```

`development` 也得到同樣的訊息。**我們安裝的官方 binary 沒有內建模型。** 要用 release 模式得自己建置 LLVM，並用 `-DLLVM_INLINER_MODEL_PATH=` 指定模型；development 模式則需要 TFLite。這兩種模式本章都沒有實測。

不過第三種可以。它不需要額外的函式庫，正好適合拿來學習：

```bash
mkfifo ch.in ch.out
clang -Oz -c lapi.bc -o lapi.o -mllvm -enable-ml-inliner=release \
  -mllvm -inliner-interactive-channel-base=ch \
  -mllvm -inliner-interactive-include-default
```

clang 會停下來等人回答。`ch.out` 送出的內容長這樣：

```
{"features":[{"name":"sroa_savings","type":"int64_t","port":0,"shape":[1]}, ...],"advice":{"name":"inlining_decision",...}}
{"context":""}
{"observation":0}
<39 個 int64 的二進位資料><換行>
```

每一筆 observation 是一個呼叫點。外部程式把 8 個位元組的答案（0 或 1）寫進 `ch.in`，clang 才繼續。

## 動手做：訓練一個 inlining 政策

以下是**玩具**。它和 MLGO 用同一個接口、同一種目標，但規模差了好幾個數量級，結論只適用於這個小語料。

設計選擇：

- **政策**：10 個特徵的線性函式，大於 0 就 inline。論文用的是神經網路。
- **起點**：先模仿內建啟發式，稱為**行為複製（behavioral cloning）**。從隨機政策開始會浪費大量編譯在明顯很差的決定上。
- **改進**：**evolution strategies（ES）**。隨機擾動參數，各編譯一遍，往結果好的方向移動。它不需要知道「哪一個決定造成好結果」，只看最後的總大小。論文比較了 ES 與 policy gradient 兩種方法。

```python
"""玩具版 MLGO：用真正的 clang 當環境，學一個 inlining-for-size 政策。

用法：
  mlinline.py prepare <語料目錄> <C 原始碼...>     轉成未最佳化的 bitcode
  mlinline.py train   <語料目錄> <輸出.json>       行為複製 + evolution strategies
  mlinline.py eval    <語料目錄> <政策.json>       和 -Oz 內建啟發式比較
"""
import json, os, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

# 從編譯器送來的特徵裡挑 10 個；其餘忽略
FEATURES = ["cost_estimate", "callee_basic_block_count", "callee_users",
            "caller_basic_block_count", "caller_users", "callsite_height",
            "nr_ctant_params", "simplified_instructions",
            "last_call_to_static_bonus", "node_count"]
JOBS = 4

def squash(v):
    """壓縮數量級：特徵有的是 0/1，有的上萬。保留正負號。"""
    v = np.asarray(v, dtype=float)
    return np.sign(v) * np.log1p(np.abs(v))

def text_size(obj):
    out = subprocess.run(["llvm-size", obj], capture_output=True, text=True, check=True)
    return int(out.stdout.splitlines()[1].split()[0])

def compile_default(bc):
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["clang", "-Oz", "-c", bc, "-o", f"{d}/o.o"], check=True)
        return text_size(f"{d}/o.o")

def compile_with(bc, decide):
    """編譯 bc；每遇到一個呼叫點就問 decide(x, 內建答案)。回傳 (大小, 紀錄)。"""
    log = []
    with tempfile.TemporaryDirectory() as d:
        ch = f"{d}/ch"
        os.mkfifo(ch + ".in"); os.mkfifo(ch + ".out")
        proc = subprocess.Popen(
            ["clang", "-Oz", "-c", bc, "-o", f"{d}/o.o",
             "-mllvm", "-enable-ml-inliner=release",
             "-mllvm", f"-inliner-interactive-channel-base={ch}",
             "-mllvm", "-inliner-interactive-include-default"])
        with open(ch + ".in", "wb", buffering=0) as tx, open(ch + ".out", "rb") as rx:
            specs = json.loads(rx.readline())["features"]     # 標頭：特徵清單
            names = [s["name"] for s in specs]
            pick = [names.index(f) for f in FEATURES]
            fmt = f"<{len(names)}q"                           # 每個特徵一個 int64
            while line := rx.readline():
                if b'"context"' in line: continue
                vals = struct.unpack(fmt, rx.read(struct.calcsize(fmt)))
                rx.readline()                                 # 資料後面的換行
                x = squash([vals[i] for i in pick])
                a = int(decide(x, vals[names.index("inlining_default")]))
                tx.write(struct.pack("<q", a))
                log.append((x, vals[names.index("inlining_default")], a))
        if proc.wait() != 0: raise RuntimeError(f"clang failed on {bc}")
        return text_size(f"{d}/o.o"), log

def linear(theta):
    return lambda x, _default: float(theta[:-1] @ x + theta[-1]) > 0

def total_size(files, theta, pool):
    return sum(r[0] for r in pool.map(lambda f: compile_with(f, linear(theta)), files))

def clone_default(files, pool):
    """行為複製：用 logistic regression 模仿內建啟發式的答案。"""
    logs = [r for _, log in pool.map(
        lambda f: compile_with(f, lambda x, default: default), files) for r in log]
    X = np.array([np.append(x, 1.0) for x, _, _ in logs])
    y = np.array([d for _, d, _ in logs], dtype=float)
    theta = np.zeros(X.shape[1])
    for _ in range(5000):
        p = 1 / (1 + np.exp(-np.clip(X @ theta, -30, 30)))
        theta -= 0.05 * X.T @ (p - y) / len(y)
    agree = np.mean((X @ theta > 0) == (y > 0))
    print(f"行為複製：{len(y)} 個呼叫點，內建啟發式 inline 了 {y.mean():.0%}，模仿一致率 {agree:.1%}")
    return theta

def train(files, out, iters=30, pop=8, sigma=0.3, lr=0.3, seed=0):
    rng = np.random.default_rng(seed)
    with ThreadPoolExecutor(JOBS) as pool:
        base = sum(pool.map(compile_default, files))
        theta = clone_default(files, pool)
        best, best_size = theta.copy(), total_size(files, theta, pool)
        print(f"-Oz 內建 {base}，模仿者 {best_size} ({best_size / base - 1:+.2%})")
        for it in range(iters):
            eps = rng.standard_normal((pop, theta.size))
            eps = np.concatenate([eps, -eps])                 # 成對擾動，降低變異
            sizes = np.array([total_size(files, theta + sigma * e, pool) for e in eps])
            for e, s in zip(eps, sizes):
                if s < best_size: best, best_size = theta + sigma * e, s
            reward = -(sizes - sizes.mean()) / (sizes.std() + 1e-9)
            theta = theta + lr * reward @ eps / len(eps) / sigma
            if it % 5 == 4:
                print(f"第 {it + 1:2} 輪：族群平均 {sizes.mean() / base - 1:+.2%}，"
                      f"目前最佳 {best_size / base - 1:+.2%}", flush=True)
    Path(out).write_text(json.dumps(dict(zip(FEATURES + ["bias"], best)), indent=1))

def evaluate(files, policy):
    theta = np.array(list(json.loads(Path(policy).read_text()).values()))
    with ThreadPoolExecutor(JOBS) as pool:
        base = list(pool.map(compile_default, files))
        ours = [r[0] for r in pool.map(lambda f: compile_with(f, linear(theta)), files)]
        never = [r[0] for r in pool.map(lambda f: compile_with(f, lambda x, d: 0), files)]
    b = sum(base)
    print(f"{len(files)} 個檔案，-Oz 內建 {b} bytes")
    print(f"  學到的政策 {sum(ours)} ({sum(ours) / b - 1:+.2%})，"
          f"{sum(o < x for o, x in zip(ours, base))} 個變小、{sum(o > x for o, x in zip(ours, base))} 個變大")
    print(f"  永不 inline {sum(never)} ({sum(never) / b - 1:+.2%})")

if __name__ == "__main__":
    mode, corpus = sys.argv[1], Path(sys.argv[2])
    if mode == "prepare":
        corpus.mkdir(parents=True, exist_ok=True)
        for src in sys.argv[3:]:
            subprocess.run(["clang", "-Oz", "-Xclang", "-disable-llvm-passes", "-w",
                            "-emit-llvm", "-c", src, "-o", corpus / (Path(src).stem + ".bc")],
                           check=True)
        sys.exit()
    files = sorted(str(p) for p in corpus.glob("*.bc"))
    train(files, sys.argv[3]) if mode == "train" else evaluate(files, sys.argv[3])
```

幾個值得注意的地方：

- `compile_with` 是整個「環境」。它不是模擬器，是真的 clang，所以學到的是真實的行為。
- `squash` 把特徵壓到相近的範圍。`cost_estimate` 可能是幾千，`callsite_height` 是個位數，不壓縮的話，大的數字會蓋掉其他特徵。
- 擾動成對出現（`eps` 和 `-eps`），可以抵消一部分隨機性。

### 語料

用 Lua 5.4.7 的核心切成兩半：檔名 `l[a-m]*` 的 17 個檔案訓練，`l[n-z]*` 的 15 個檔案測試（不含 `lua.c`、`luac.c`）。另外拿 zlib 1.3.1 的 11 個檔案，看換一個專案還有沒有效。

```bash
python3 mlinline.py prepare lua_train lua-5.4.7/src/l[a-m]*.c
python3 mlinline.py train lua_train p.json
python3 mlinline.py eval lua_test p.json
```

### 結果

訓練過程：

```
行為複製：1188 個呼叫點，內建啟發式 inline 了 15%，模仿一致率 100.0%
-Oz 內建 95904，模仿者 95904 (+0.00%)
第  5 輪：族群平均 +0.23%，目前最佳 -0.25%
第 10 輪：族群平均 -0.05%，目前最佳 -0.30%
第 15 輪：族群平均 -0.06%，目前最佳 -0.31%
第 20 輪：族群平均 +0.52%，目前最佳 -0.31%
第 25 輪：族群平均 -0.15%，目前最佳 -0.31%
```

評估：

| 語料 | `-Oz` 內建 | 學到的政策 | 永不 inline |
|---|---|---|---|
| Lua 訓練集 | 95904 | 95605（−0.31%） | 102524（+6.90%） |
| Lua 測試集 | 87351 | 87230（−0.14%） | 93783（+7.36%） |
| zlib | 59595 | 59595（±0） | 60461（+1.45%） |

30 輪訓練加上評估共花了不到 9 分鐘（Ryzen 7 5700G、4 個並行編譯，同機有其他工作）。

### 怎麼解讀

**它學到了一點東西，但很少。** 0.31% 離論文的「最多 7%」差很遠。模型是線性的、語料只有 17 個檔案、只訓練 30 輪，三者都可能是原因，這個實驗無法區分。

**模仿一致率 100% 不是模型厲害。** `-Oz` 的內建決策大致就是「成本低於門檻」，而 `cost_estimate` 已經是特徵之一。線性函式剛好能表示一條門檻。

**它學到的是「更願意 inline」。** 逐一比較訓練集的決定：

```
內建 inline、我們也 inline      197
內建不要、我們也不要            978
內建不要、我們卻 inline          56
內建 inline、我們不要             0
```

所有改變都是同一個方向。你可能以為縮小體積就該少 inline，資料說的是相反：在 `-Oz` 下多 inline 一些小函式，省下的呼叫序列與後續化簡，比複製的程式碼更多。「永不 inline」那一欄大了 7%，也是同樣的道理。

**贏得不平均。** 訓練集 17 個檔案裡只有 3 個變小（`lcode` −158、`ldebug` −127、`lapi` −35），2 個變大（`lauxlib` +11、`ldump` +10），其餘不變。只報總和會掩蓋這件事。

**換了領域就沒用。** 測試集的收穫剩一半不到，而且變大的檔案（3 個）比變小的（2 個）多；zlib 完全沒有改變。訓練語料不代表使用情境時，學來的政策沒有保證。這和 [Ch 20](./20-pgo.md) 的訓練負載是同一個問題，只是換了一層。

**一個旋鈕幾乎做得到同樣的事。** 任何學習方法都該和最簡單的替代方案比。`-Oz` 的 inline 門檻預設是 5，我們直接掃描 `-mllvm -inline-threshold=N`：

| N | Lua 訓練集 | Lua 測試集 | zlib |
|---|---|---|---|
| 0 | 96060 | 87206 | 59595 |
| 5（預設） | 95904 | 87351 | 59595 |
| 15 | 95718（−0.19%） | **87110（−0.28%）** | 59600 |
| 25 | 96173 | 87590 | 59685 |
| 50 | 96294 | 89626 | 59816 |
| 學到的政策 | **95605（−0.31%）** | 87230（−0.14%） | 59595 |

在訓練集上，學到的政策贏；在沒看過的測試集上，把 5 改成 15 贏得更多，而且只要編譯幾輪。這個玩具沒有證明學習比調參數好，只證明了流程走得通。語料夠大、模型夠強時結論可能不同，但那需要論文等級的證據，不是這裡的數字。

權重本身可以讀，但不要過度解釋：

```
cost_estimate            -4.12      越貴越不 inline
node_count               +3.36      模組的函式越多越傾向 inline
simplified_instructions  -1.30
callsite_height          +0.31
```

第一個符合直覺。第二個很可疑：17 個檔案只有 17 種模組規模，它可能只是在記住「哪個檔案」，而不是學到規律。這是過度配適（overfitting）的典型徵兆。

## 真正的 MLGO 多了什麼

**Reward 的分配。** 我們只用總大小。MLGO 論文也討論了這點：單一決定的影響很難量，因為它會改變後面所有決定，所以可以直接用整個模組的總獎勵。

**保險絲。** 模型如果一直回答「inline」，IR 會爆炸。LLVM 的 ML advisor 記錄模組的初始大小，成長超過 `-ml-advisor-size-increase-threshold`（預設 2.0 倍）之後就停止 inline。學習的元件外面要有寫死的上限。

**暫存器配置。** 第二個應用在 greedy 暫存器配置器：暫存器不夠時，要把哪個變數趕出去？和 inlining 有兩個差異：

- 動作不是是／否，而是從一串候選裡**選一個**，不合法的候選用遮罩（mask）蓋掉。正確性與政策分離的原則在這裡以遮罩呈現。
- 目標是速度。每次都實際執行太慢，所以訓練時用估計的分數：依區塊頻率加權計算 spill、reload 等指令的數量。代價是模型最佳化的是**估計值**，不是真正的時間。

## 部署與可重現性

把模型放進編譯器，工程上最先被問的通常不是效果，而是下面幾件事。

**同樣的輸入會不會得到同樣的輸出？** 編譯器必須是確定性的，否則建置快取、除錯、可重現建置（reproducible build）全都失效。MLGO 的做法是離線訓練：模型凍結之後連進 clang，推論只是一個固定的函式。它不會邊編譯邊學習。模型的版本等於編譯器的版本。

**使用者需要裝 ML 框架嗎？** Release 模式不用。模型已經變成原生程式碼。

**壞掉了怎麼除錯？** 手寫啟發式可以下中斷點看為什麼；模型只能說「分數是 0.3」。實務上靠 optimization remarks 記錄每個決定，再逐一比對。

**模型會不會過期？** 會。LLVM 的其他 pass 改變之後，特徵的分布跟著改變，同一個模型可能不再合適。需要有人定期重新評估，這是長期成本。

**資安角度。** 模型是建置工具鏈的一部分，來源和完整性要像編譯器本身一樣管理。由於合法性檢查在模型之外，被竄改的模型照設計不會讓編譯結果語意錯誤，但它仍能影響哪些函式被 inline，連帶改變程式碼佈局，以及哪些潛藏的 UB 會顯現出來。

## 對比與取捨

| | 手寫啟發式 | Autotuning（逐程式搜尋） | MLGO |
|---|---|---|---|
| 編譯時的代價 | 很低 | 很高，每個程式都要搜尋 | 一次推論 |
| 事前成本 | 人力調整 | 無 | 語料、訓練設備 |
| 對沒看過的程式 | 穩定、普通 | 不適用，每次重來 | 看語料是否相近 |
| 可解釋 | 高 | 中（有最佳設定可看） | 低 |
| 適合 | 預設值 | 少數關鍵程式 | 大量相似的程式碼 |

最後一列是關鍵。一家公司有上億行風格相近的程式碼，在意每 1% 的體積，訓練一次可以攤提到所有建置。個人專案直接用 `-Oz`、LTO 和 PGO，收穫大得多，也容易理解。

為什麼不用大型語言模型逐個呼叫點回答？以 LLVM 的使用方式來說，每個模組有成百上千次詢問，推論必須很便宜且完全確定。這裡需要的是小模型。

## 踩雷集錦

1. **以為安裝 clang 就有 MLGO**：官方 binary 會直接報錯。有旗標不代表有模型。
2. **忘記換 `-Oz`**：inlining 模型的訓練目標是體積，旗標說明也寫著目前只針對 `-Oz` 訓練。拿去配 `-O3` 期待變快，沒有依據。
3. **只看訓練集**：−0.31% 在測試集剩 −0.14%，在 zlib 是 0。至少要留一份完全沒碰過的資料。
4. **reward 選錯**：若用 IR 指令數代替 `.text` 大小，訓練會快很多，但模型會學著討好 IR 指令數。替代指標和真正的目標差多少，要先量。
5. **忘記和簡單的方法比**：本章的模型在測試集上輸給「把門檻從 5 改成 15」。沒有做這個對照，就會誤以為模型有用。
6. **照抄文件裡的旗標**：23.1.8 的 MLGO 文件寫 `-regalloc-evict-advisor`，實際可用的是 `-regalloc-enable-advisor`。這一塊改動頻繁，用 `clang -mllvm --help-hidden` 確認。

## 進階：再往深一層

**MDP 的視角。** Inliner 走訪呼叫圖的順序是固定的，每一步的狀態是「目前的呼叫圖加上目前的呼叫點」，動作改變呼叫圖，形成一個馬可夫決策過程（Markov decision process）。真實狀態太大，特徵是它的壓縮版本。壓縮時丟掉的資訊，模型再大也學不回來。所以特徵設計常比模型架構重要。

**特徵的方向。** 除了手選的數字，23.1.8 的 inliner 還可以選用 IR2Vec，把函式的 IR 內容轉成向量。它試圖補上「形狀相同但內容不同」的函式差異。本章未實測。

## 動手練習

1. 上面的門檻掃描是用訓練集和測試集一起看的，這樣算作弊嗎？寫出一個公平的流程：只准用訓練集選 N，再到測試集評估。結論有沒有改變？
2. 把 `node_count` 從 `FEATURES` 移除後重新訓練。訓練集與測試集的差距變大還是變小？這支持還是反駁「它在記檔案」的說法？
3. 把 `text_size` 換成 `clang -S` 的輸出行數，重新訓練，再用真正的 `.text` 大小評估。

<details>
<summary>第 1 題思路</summary>

只看訓練集，表中最小的是 N = 15（95718），所以選 15，再看測試集得到 87110，結論不變。如果最佳的 N 在兩邊不同，就必須接受訓練集選出來的那個，不能回頭改。表裡只列了幾個 N，用更細的間隔掃描時，這個差別會更明顯，請自己試。

</details>

## 本章重點整理

- 適合學習的決策：任何選擇都合法、彼此影響、結果量得到。合法性永遠由寫死的檢查負責。
- LLVM 有 release、development、interactive 三種接法；官方 binary 只有 interactive 能直接用。
- 我們的玩具在訓練集省 0.31%，在未見過的專案沒有收穫。語料的代表性決定上限。
- 部署時最重要的是確定性：離線訓練、凍結模型、當成編譯器的一部分。

## 自我檢核

- [ ] 能說明為什麼模型再差也不會讓程式算錯
- [ ] 舉出一個適合、一個不適合交給模型的編譯器決策，並說明理由
- [ ] 為什麼 MLGO 先做體積而不是速度？
- [ ] 有人說「我們的模型讓體積少 3%」，你會追問哪三件事？
- [ ] 能說明為什麼編譯器裡的模型不應該線上學習

## 延伸閱讀

### 論文

- **[MLGO: a Machine Learning Guided Compiler Optimizations Framework](https://arxiv.org/abs/2101.04808)** — Trofin、Qian、Brevdo、Lin、Choromanski、Li（2021）
  - **讀哪裡**：問題如何寫成 MDP、訓練方法的比較，以及模型在不同專案和不同時間點的泛化結果
  - **能學到什麼**：真實規模下的取捨，以及為什麼先選體積
  - **前提知識**：Ch 18 的 inliner；RL 術語看本章的表即可

### 官方文件

- **[LLVM：Machine Learning - Guided Optimization](https://llvm.org/docs/MLGO.html)**
  - **讀哪裡**：開頭的概觀、「Interactive Mode」與 model runner 的說明
  - **能學到什麼**：接口的完整規格；要替自己的 pass 接模型就從這裡開始
  - **前提知識**：寫過 LLVM pass（Ch 9）
- **[google/ml-compiler-opt](https://github.com/google/ml-compiler-opt)**
  - **讀哪裡**：README，以及 inlining 的示範文件
  - **能學到什麼**：完整的訓練流程、需要的硬體，以及預訓練模型的取得方式
  - **前提知識**：能自己建置 LLVM

### 文章

- **[MLGO: A Machine Learning Framework for Compiler Optimization](https://research.google/blog/mlgo-a-machine-learning-framework-for-compiler-optimization/)** — Google Research Blog（2022）
  - **讀哪裡**：整篇
  - **能學到什麼**：作者用圖解釋 inlining 與暫存器配置兩個案例
  - **前提知識**：無

Part 4 從 e-graph、超最佳化走到學習的政策，三者都在回答同一個問題：選擇太多時，怎麼找到好的那一個。接下來動手做一個。

→ [練習 C：迷你 e-graph](./practice-c-mini-egraph.md)
