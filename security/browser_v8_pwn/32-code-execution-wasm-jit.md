# Ch 32 — WASM/JIT 與程式碼執行（導讀）

> **目標**：理解為什麼 **WebAssembly（WASM）與 JIT** 是從「記憶體讀寫」通往「程式碼執行」的經典方向——它們涉及**可執行記憶體**，而可執行記憶體是控制流劫持的天然目標。本章為**導讀頁**，建立概念定位，實作指向公開研究。

> **關於這一章**：WASM/JIT 相關的程式碼執行技法實作（可直接用於建構利用）本課不在站內展開，改導讀呈現，符合 repo 理解與防禦定位。

## 為什麼 WASM/JIT 是程式碼執行的管道

利用的常見終極目標是**執行自己的程式碼**（而非只讀寫資料）。這需要把資料變成「被 CPU 當指令執行的東西」——也就是取得或影響**可執行記憶體（executable memory）**。純 JS 物件都在不可執行的資料頁；但有兩種東西天生涉及可執行記憶體：

```
  JIT code：TurboFan/Maglev 把熱 JS 編成機器碼，放在可執行頁（Ch 15）
  WASM code：WebAssembly 模組被編譯成機器碼，也放在可執行記憶體
```

這就是為什麼 WASM/JIT 是程式碼執行的經典管道：**它們是 renderer 內少數「資料會變成可執行指令」的地方**。概念上的方向（細節見公開研究）是設法影響這些可執行記憶體的內容或跳轉目標，把控制流導向攻擊者的指令。

一句話：**要執行程式碼，就得碰可執行記憶體；renderer 內可執行記憶體主要來自 JIT 與 WASM——所以它們是程式碼執行的天然戰場。**

## 緩解讓這條路變難（但沒封死）

[Ch 38](./38-mitigations-defense.md) 的 JIT 硬化正是針對這條路：

```
  W^X（可寫不可執行 / 可執行不可寫）：不能直接寫 JIT/WASM 的可執行頁
  constant blinding（常數致盲）：防把 shellcode 位元組藏進 JIT 常數
  WASM 記憶體的限制、頁權限控制
```

後果：直接「寫 shellcode 進可執行頁」多半被 W^X 擋住，於是這條路往往要配合**其他手法**（如 ROP/JOP 式地重用既有可執行片段、或攻擊 JIT/WASM 編譯過程讓它產出對攻擊者有利的機器碼）。這也是為什麼程式碼執行不是「有任意寫就自動有」——可執行記憶體被層層保護。

## 與 sandbox 的關係

在 heap sandbox（Ch 28）下，WASM/JIT 還有另一層意義：**它們的某些結構在 cage 外**（可執行記憶體不在 pointer-compressed 的資料 cage 裡）。所以攻擊 WASM/JIT 既是「通往程式碼執行」的方向，也可能是「跨出 cage」（Ch 31 的逃逸技法之一）的方向——兩個目標在這裡重疊。這也是為什麼 WASM/JIT 在現代 V8 利用裡特別受關注。

## 在整條鏈的位置

```
  cage 內任意讀寫（Ch 25）
       │ 攻擊 WASM/JIT 的可執行記憶體 / 跨 cage 結構
       ▼
  程式碼執行 and/or 跨出 cage → renderer 全權 →（牆②，kernel_pwn，Ch 39）
```

## 自我檢核

- [ ] 能解釋為什麼「執行程式碼」需要碰可執行記憶體，以及 renderer 內它主要來自哪裡。
- [ ] 能說出 W^X / constant blinding 怎麼讓「直接寫 shellcode」變難，以及攻擊者因此要配合什麼手法。
- [ ] 能解釋為什麼 WASM/JIT 在 sandbox 下同時是「程式碼執行」和「跨出 cage」的方向。
- [ ] 能把 WASM/JIT 程式碼執行放進整條利用鏈的正確位置。

## 延伸閱讀（技法細節在這裡學）

- **[V8 WASM/JIT 相關 Project Zero 分析](https://googleprojectzero.blogspot.com/)**
  - **讀哪裡**：涉及 JIT/WASM 可執行記憶體與 W^X 繞過的段落。
  - **前提**：Ch 15、Ch 38。
- **[JIT spraying / constant blinding 繞過相關研究](https://saelo.github.io/)**
  - **讀哪裡**：把資料變可執行、或繞過 W^X 的經典手法。
  - **前提**：本章 + Ch 38。
- **[The V8 Sandbox（docs/sandbox.md）](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/docs/sandbox.md)**
  - **讀哪裡**：JIT/WASM 可執行記憶體與 cage 的關係。
  - **前提**：本章 + Ch 28。

機制與方向都定位好了。下一章（導讀）用一篇公開的真實 sandbox escape 研究，把 Part 5 的概念串成一個完整案例的指引。

→ [Ch 33 真實逃逸研究導讀](./33-writeup-teardown-sandbox-escape.md)
