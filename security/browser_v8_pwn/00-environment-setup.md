# Ch 0 — 環境搭建：build d8、debug 工具、版本釘定

> **目標**：把 V8 的命令列殼層 `d8` 從原始碼 build 出來（debug 與 release 兩個版本），設好 gdb 除錯環境，學會用 `--allow-natives-syntax` + `%DebugPrint` 把一個 JavaScript 物件的記憶體佈局印出來。這章之後，你有一個「看得見物件」的受控實驗場。

> **環境**：本課以 **V8 13.x 系列**（對應 2025 年的 Chrome stable 線）為基準，host 為 **x86-64 Linux**（Ubuntu 22.04/24.04 實測路徑最順；WSL2 可以）。V8 版本更新極快，flag 名稱與預設值會變——本章所有指令都會教你**怎麼釘定一個確切版本**，而不是要你記某個 magic tag。

> **先說清楚定位**：本課所有實驗都在**你自己 build 的 `d8`** 或自架的 vulnerable lab 上進行，目的是理解 V8 的機制與防禦。`d8` 是 V8 官方的測試殼層，不是 Chrome；在它上面做任意讀寫、看物件佈局，就是 V8 開發者自己每天在做的事。涉及真實 CVE 時，我們講原理與 PoC 等級概念，不針對任何線上服務。

---

## 為什麼需要這個？

你可能想：學 V8 利用，直接拿一個現成的 `d8` binary（例如 `apt` 裝個 nodejs、或抓別人編好的）不就好了？

不行，原因有三個，而且每個都會在後面幾章反覆咬你：

1. **你需要 debug build 的「斷言」當老師**。V8 的 debug build 開了大量 `DCHECK`（debug-only assertion）。當你把一個物件的型別搞混、把長度改到不一致時，release build 可能默默地給你一個垃圾值或直接 segfault，而 debug build 會在**第一個不變式被破壞的地方**就停下來告訴你「你違反了 `length <= capacity`」。這對學習是黃金——它把「哪裡開始錯」直接指給你看。

2. **你需要源碼和 binary 版本完全對齊**。V8 的物件佈局（Map 在 offset 多少、elements 指標在 offset 多少）是**版本特定**的。拿 A 版本的源碼去讀 B 版本的 binary，offset 全錯。自己 build 保證源碼、符號、binary 三者同一個 commit。

3. **你需要能切換關鍵編譯選項**。pointer compression 開不開、heap sandbox 開不開、`%DebugPrint` 詳不詳細——這些是 **build 時決定**的（`gn` args），不是跑的時候給 flag 能改的。學習初期我們會先關掉 sandbox 把原語練熟，到 Part 5 再打開它來學逃逸。沒有自己的 build，你連這個開關都碰不到。

一句話：**V8 利用的第一個工具不是 debugger，是一個你完全掌握的 `d8`**。

## 先建立直覺

把整套工具鏈想成三層，由下往上：

```
  depot_tools            ← Google 的建置工具包（fetch / gclient / gn / ninja）
      │  抓源碼、管依賴、產生建置檔
      ▼
  v8 源碼樹 + out/ 目錄   ← 一份源碼，可以有多個 out 設定（debug / release / 自訂）
      │  autoninja 編譯
      ▼
  d8  （+ 符號 + gdbinit）← 你的實驗場：跑 JS、開 natives syntax、接 gdb
```

關鍵心智模型：**一份源碼，多個 `out/` 設定**。你不需要為了 debug 和 release 各 clone 一次。同一棵 `v8/` 樹下，`out/x64.debug/` 和 `out/x64.release/` 是兩套獨立的編譯產物，各有自己的 `args.gn`。切換只是換 `-C` 指到哪個目錄。

> 如果你完全沒碰過 Chromium 系的建置（`gn` + `ninja`），不用緊張——你不需要懂它們的全部，本章只用到固定的幾條指令。`gn` 負責「把設定變成建置圖」，`ninja`（我們用包了一層的 `autoninja`）負責「照圖編譯」。

## 第一步：depot_tools 與抓源碼

`depot_tools` 是 Google 的工具包，`fetch`、`gclient`、`gn`、`ninja`、`autoninja` 都在裡面。

```bash
# 1. 取得 depot_tools 並加進 PATH
git clone https://chromium.googlesource.com/chromium/tools/depot_tools.git
export PATH="$PWD/depot_tools:$PATH"       # 建議寫進 ~/.bashrc

# 2. 抓 V8 源碼（fetch 會一併設定 gclient 並拉下所有依賴，第一次很久）
mkdir v8-dev && cd v8-dev
fetch v8
cd v8
```

`fetch v8` 是**一次性**的 checkout：它設定好 `.gclient`、clone V8 本體，並透過 `gclient sync` 把所有第三方依賴（build 工具、ICU、測試套件等）拉齊。之後你 `git pull` 更新源碼後，要再跑一次 `gclient sync` 讓依賴跟上。

> **未實測聲明**：`fetch v8` 會下載數 GB 並需要穩定網路，本章的建置流程**未在這個寫作環境實際執行**，指令依據 V8 官方「Building V8 from source」文件與社群實作整理（見延伸閱讀）。在你自己的機器上照跑即可；若某個 flag 名稱對不上，以你 checkout 版本的 `BUILD.gn` 為準（見下文「版本釘定」）。

## 第二步：版本釘定（這步最重要，別跳過）

V8 的 tag 直接對應 Chrome 版本。要讓本課後面所有 offset、flag 和你對得上，**選一個確切 tag 並記下來**：

```bash
# 看最近的 release tag（數字越大越新；形如 13.8.500258）
git tag | grep -E '^13\.' | tail -20

# 釘定到某個 tag，然後讓依賴同步到這個版本
git checkout 13.8.500258           # ← 換成你選的 tag
gclient sync -D                    # -D 會移除該版本不再需要的舊依賴
```

為什麼要釘？因為下一章開始我們會講「Map 在物件的 offset 0、elements 在 offset 8（壓縮指標各 4 bytes）」這種**版本敏感**的事實。你用 `git checkout` 把版本固定，才能在 gdb 裡對出一模一樣的數字。本課正文的 offset 以 13.x 為例，但**真正的來源永遠是你這份 build**——我們會教你怎麼自己量（Ch 3、Ch 4）。

> 踩雷預告：很多人跟教學跟到一半 offset 全對不上，十之八九是「教學用的 V8 版本和自己 build 的不同」。釘版本是省下未來好幾小時 debug 的保險。

## 第三步：設定兩個 build

我們要兩個設定：一個 **debug**（慢、有 DCHECK、學習用），一個 **release**（快、接近真實、驗證 exploit 穩定性用）。

先用 V8 的 `gm.py` 包裝器產生標準設定，再手動編輯 `args.gn` 加上利用研究需要的選項：

```bash
# gm.py 會建立 out/x64.debug 並寫好一份預設 args.gn
python3 tools/dev/gm.py x64.debug
python3 tools/dev/gm.py x64.release
```

接著把學習用的選項寫進 debug 設定的 `args.gn`。用 `gn args`（會開編輯器）或直接寫檔：

```bash
# 編輯 out/x64.debug/args.gn，確保含以下幾行
cat >> out/x64.debug/args.gn <<'GN'
is_debug = true
target_cpu = "x64"
v8_enable_object_print = true      # 讓 %DebugPrint 印出詳細物件結構
v8_enable_disassembler = true      # 能 dump JIT 出來的機器碼
v8_enable_sandbox = false          # 學習初期先關 sandbox（Part 5 再開）
symbol_level = 2                   # 完整符號，gdb 好讀
GN

gn gen out/x64.debug                # 重新產生建置圖，讓新 args 生效
```

幾個選項的意義，之後章節會一直用到：

| gn arg | 作用 | 為什麼本課要它 |
|---|---|---|
| `v8_enable_object_print` | 開啟 `Object::Print()` | `%DebugPrint` 才會印出 Map/elements/properties 的詳細結構，而不只是一個位址 |
| `v8_enable_disassembler` | 內建反組譯器 | Part 3 看 TurboFan 產生的機器碼、Part 4/5 看 JIT code 區要用 |
| `v8_enable_sandbox` | V8 heap sandbox（ubercage） | 預設值綁 pointer compression；**初學先關**，原語練熟後 Part 5 開成 `true` 學逃逸 |
| `v8_enable_pointer_compression` | 壓縮指標（x64 預設開） | 影響物件佈局與 addrof 回傳值（Ch 3、Ch 27）；本課維持預設開 |

> 認識論誠實：`v8_enable_sandbox` 的**預設**在新版 V8 是「跟隨 pointer compression」——也就是 x64 上預設會是 **on**。所以上面那行 `= false` 是我們**刻意覆蓋**成關閉，方便初學。這點各版本 `BUILD.gn` 可能微調，請以你版本的 `BUILD.gn` 裡 `v8_enable_sandbox` 的宣告為準。

## 第四步：編譯 d8

```bash
autoninja -C out/x64.debug d8      # debug build（慢，但 DCHECK 會教你）
autoninja -C out/x64.release d8    # release build（快）
```

`autoninja` 是 `ninja` 的包裝，會自動處理平行度與（Google 內網的）分散式編譯。產物是 `out/x64.debug/d8`。

跑跑看：

```bash
$ out/x64.debug/d8
V8 version 13.8.500258
d8> 1 + 1
2
d8> console.log("hello")
hello
d8>
```

能進到 `d8>` 提示字元，第一關就過了。

> **未實測**：上面的版本字串與 REPL 互動是示意預期輸出（本寫作環境未 build V8）。你自己 build 出來的 version 字串會是你 checkout 的 tag。

## 底層機制：`%DebugPrint` 怎麼讓你看見物件

這是整章的重點工具。`d8` 預設不開 V8 的「natives syntax」——那些以 `%` 開頭的內部 runtime 函式（`%DebugPrint`、`%OptimizeFunctionOnNextCall` 等）。加上 `--allow-natives-syntax` 才能用：

```bash
out/x64.debug/d8 --allow-natives-syntax
```

然後：

```js
d8> let a = [1, 2, 3];
d8> %DebugPrint(a);
```

你會看到類似這樣的輸出（**示意，未實測**；實際位址每次跑都不同）：

```
DebugPrint: 0x1f2c00049c1d: [JSArray]
 - map: 0x1f2c00258bd9 <Map(PACKED_SMI_ELEMENTS)> [FastProperties]
 - prototype: 0x1f2c00245f25 <JSArray[0]>
 - elements: 0x1f2c00049c0d <FixedArray[3]> [PACKED_SMI_ELEMENTS]
 - length: 3
 ...
0x1f2c00258bd9: [Map] ...
```

這幾行就是你未來幾十章都在打交道的東西，先建立對應：

```
  JSArray 物件 @ 0x...9c1d
  ├─ map:      → 決定「這是什麼型別、長怎樣」（Ch 4）
  ├─ prototype
  ├─ elements: → 真正存 [1,2,3] 的 backing store（Ch 6、Ch 10 的主角）
  └─ length:   3   ← 注意這個 length 和 elements 的實際容量是「兩個數字」
```

> 先記住最後一行那個伏筆：**`length` 和 `elements` 的實際容量是分開存的兩個數字**。當我們有辦法讓這兩個數字不一致（`length` 比容量大），就是 Ch 10 的 OOB。現在不用懂怎麼做到，先知道「它們是分開的」就好——這不影響你現在理解物件長相。

兩個配套的內部函式也先認識：

- `%DebugPrintPtr(addr)`：給一個位址，印出該位址上的物件（手上只有一個數字、想知道它是什麼時用）。
- `%SystemBreak()`：在這個點觸發一個 breakpoint（`int3`），讓你在 gdb 裡停下來。比在源碼下中斷點更快定位。

## 進一步：接上 gdb 與 V8 的 gdb 輔助

V8 自帶一份 gdb 輔助腳本 `tools/gdbinit`，提供 `job`（JS object）等指令，直接在 gdb 裡印 V8 物件。

```bash
# ~/.gdbinit 或當場 source
echo "source /path/to/v8/tools/gdbinit" >> ~/.gdbinit

# 開一個會停在 natives 觸發點的 session
gdb --args out/x64.debug/d8 --allow-natives-syntax poc.js
```

在 `poc.js` 裡用 `%SystemBreak()` 標停點，進 gdb 後：

```
(gdb) run
# ... 命中 %SystemBreak 的 int3 ...
(gdb) job 0x1f2c00049c1d      # 印出該位址的 JS 物件（等同 %DebugPrint 的 gdb 版）
(gdb) x/8gx 0x1f2c00049c1c    # 原始記憶體 dump（-1 去 tag，見 Ch 3）
```

> `job` 吃的是帶 tag 的指標，`x` 看的是原始記憶體——這兩者差一個 tag bit，為什麼差、差多少，Ch 3 專講 pointer tagging。這裡先會用。

搭配 [gef](https://github.com/hugsy/gef)（或 pwndbg）可以讓 gdb 的 heap/register 視圖更好讀，和你在 `kernel_pwn`、`osed` 裡用的是同一套習慣。

## 建一個最小 PoC 骨架

之後每章的實驗都長這樣，先把骨架定下來：

```js
// poc.js — 本課每章實驗的起手式
function hex(x) { return '0x' + x.toString(16); }

// 讓一個函式被 JIT 編譯：先呼叫很多次觸發最佳化
function jitify(f, ...args) {
  for (let i = 0; i < 100000; i++) f(...args);
}

let a = [1.1, 2.2, 3.3];     // 之後常用的 double array（Ch 6 說為什麼用 double）
%DebugPrint(a);
%SystemBreak();              // 在這裡進 gdb 看 a 的佈局
```

```bash
out/x64.debug/d8 --allow-natives-syntax poc.js
```

> **動手弄壞它**（這章唯一的實作作業，別跳）：把 `a` 改成 `[1, 2, 3]`（整數），再 `%DebugPrint` 一次，比較兩次輸出裡 `map` 那行的 `ELEMENTS` 標籤差在哪。你應該會看到 `PACKED_SMI_ELEMENTS` vs `PACKED_DOUBLE_ELEMENTS`。看不懂沒關係，Ch 6 會解釋——現在只是先讓你相信「同樣是 array，V8 內部用不同表示」。

## 對比與取捨：debug vs release vs 自訂

| build | 速度 | DCHECK | 用途 |
|---|---|---|---|
| `x64.debug` | 慢（數倍） | 開 | **學習主力**：不變式一破就停、錯誤訊息清楚 |
| `x64.release` | 快 | 關 | 驗證 exploit 在「接近真實」環境下穩不穩 |
| 自訂 optdebug | 中 | 可選 | `is_debug=true` + `v8_optimized_debug=true`：有符號又不致命慢，進階可選 |

學習時用 debug，到了 Part 4 要測 exploit 穩定性再換 release 跑一遍。**兩個都留著**，別刪。

## 踩雷集錦

1. **「教學 offset 和我的對不上」**：最常見，幾乎都是版本不同。釘一個 tag（第二步），本課正文 offset 當參考值，真正以你 build 的為準（Ch 3/4 教你量）。
2. **「`%DebugPrint is not defined`」**：忘了加 `--allow-natives-syntax`。natives syntax 預設關閉，是刻意的安全設計（這些函式能繞過一堆檢查）。
3. **「`%DebugPrint` 只印一個位址，沒有詳細結構」**：build 時沒開 `v8_enable_object_print=true`。改 `args.gn`、重 `gn gen`、重編。
4. **「關了 sandbox 但行為還是怪」**：`v8_enable_sandbox` 的預設跟隨 pointer compression，你以為關了其實沒關。改完 `args.gn` 要重跑 `gn gen out/x64.debug` 才生效，光改檔不重 gen 不算。
5. **debug build 慢到以為當機**：正常。debug V8 跑重一點的 JS 慢好幾倍是預期的；要測速度用 release。

## 進階：再往深一層

- **抓現成 build 省時間**：社群（如各 V8 wargame、`pwn.college` 的 browser 模組）常附預編好的 `d8` 搭配指定 commit。學習初期可用，但**要知道對應 commit** 才能對 offset；長期還是建議自己 build，才能切 gn args。
- **`--trace-turbo`**：把 TurboFan 各階段的 sea-of-nodes 圖 dump 成檔，配合 [Turbolizer](https://v8.github.io/tools/head/turbolizer/) 視覺化。Part 3 打 JIT 時這是必備，現在先知道有這工具。
- **`d8` 的其他利用相關 flag**：`--shell`（互動）、`--print-opt-code`（印最佳化後機器碼）、`--trace-deopt`（看 deopt 何時發生，Ch 17 重點）。
- **Windows / macOS**：可以 build，但本課路徑與 gdb 指令以 Linux 為準。Windows 用 `cdb`/WinDbg、產物是 `d8.exe`，差異不在本課範圍——想在 Windows 做，先讓 Linux 版跑通再移植心智模型。

## 本章重點整理

- 一份 V8 源碼、多個 `out/` 設定；學習用 debug（有 DCHECK）、驗證用 release。
- **釘定一個確切 tag**，是讓後面所有版本敏感的 offset/flag 對得上的前提。
- `--allow-natives-syntax` + `%DebugPrint`（需 `v8_enable_object_print=true`）是「看見物件」的核心工具；`%SystemBreak()` + `tools/gdbinit` 的 `job` 是接 gdb 的起手式。
- 初學先 `v8_enable_sandbox=false` 把原語練熟，Part 5 再開回來學逃逸。

## 自我檢核

- [ ] 不看筆記，能說出「為什麼學習要用 debug build 而不是直接抓一個 release d8」至少兩個理由。
- [ ] 能解釋 `--allow-natives-syntax` 為什麼預設關閉，而不只是「要加這個 flag」。
- [ ] 如果 `%DebugPrint` 只吐一個位址沒有結構，你知道要去改哪個 gn arg、然後要重跑哪一步才生效。
- [ ] 能說出 debug / release 兩個 build 各自在本課的哪個階段派上用場。

## 延伸閱讀

每條都說清楚讀哪裡、學到什麼、前提是什麼。

### 官方文件

- **[V8 — Building from source](https://v8.dev/docs/build)**
  - **讀哪裡**：整頁，重點是 `fetch v8` 與 `gm.py` 的用法；配合 [GN build config](https://v8.dev/docs/build-gn) 看 `gn args` 怎麼設。
  - **和本章的關聯**：本章第一～四步就是這兩頁的濃縮 + 利用研究需要的 gn args；官方頁是 flag 名稱變動時的最終仲裁。
  - **前提**：會基本 shell 即可。

- **[V8 `BUILD.gn`（git at google）](https://chromium.googlesource.com/v8/v8/+/refs/heads/main/BUILD.gn)**
  - **讀哪裡**：搜 `v8_enable_sandbox`、`v8_enable_pointer_compression`、`v8_enable_object_print` 三個宣告，看它們的 `default`。
  - **學到什麼**：這些開關的**預設值怎麼互相牽動**（sandbox 跟隨 pointer compression）——本章「認識論誠實」那段的依據。
  - **前提**：知道 `gn` 的 `declare_args()` 大概是什麼；不懂也能只看預設值。

### 部落格 / 技術文章

- **[Getting started with V8 exploitation](https://varik.dev/blog/v8/getting-started-with-v8-exploitation)** — var77
  - **這篇說什麼**：從建置到第一個原語的實務流程，明確給出「初學設 `v8_enable_sandbox=false` + `v8_enable_object_print=true`」這組 args。
  - **讀哪裡**：環境與 build 那一節；後半的利用等我們到 Part 4 再回來對照。
  - **為什麼值得讀**：它把「初學先關 sandbox」這個決定講清楚，正是本章的取捨。

- **[Multi-cage mode and multiple sandboxes](https://dbezhetskov.dev/multi-sandboxes/)** — Daniil Bezhetskov
  - **這篇說什麼**：pointer compression 的 cage 與 sandbox 開關在新版 V8 的關係演進。
  - **讀哪裡**：開頭對 cage 與 sandbox 預設關係的說明；細節到 Ch 27、Ch 28 再深讀。
  - **為什麼值得讀**：解釋了本章「sandbox 預設跟隨 pointer compression」背後的設計脈絡。
  - **前提**：本章讀完即可，不必先懂 sandbox 內部。

### 工具

- **[gef](https://github.com/hugsy/gef)** / **[pwndbg](https://github.com/pwndbg/pwndbg)**
  - **讀哪裡**：安裝說明即可；和你在 `kernel_pwn`/`osed` 用的同一套。
  - **和本章的關聯**：搭配 V8 的 `tools/gdbinit`，一邊用 `job` 看 V8 物件、一邊用 gef 看暫存器與原始 heap。

環境備好、能看見物件之後，下一章先拉高視角：搞清楚「瀏覽器利用」整張攻擊面地圖，以及這門課把自己定位在哪一塊、不碰哪一塊。

→ [Ch 1 瀏覽器利用全貌：攻擊面地圖與本課邊界](./01-attack-surface-overview.md)
