# Ch 31 — sandbox 逃逸技法（導讀）

> **目標**：對 V8 heap sandbox（牆①）的逃逸**技法類型**做一個概念總覽——知道有哪些方向、各攻擊什麼、各自前提，以及它們和前面機制章的對應。本章為**導讀頁**，建立分類地圖，具體技法與實作指向公開研究。

> **關於這一章**：逃逸技法的操作實作（可直接用於建構利用）本課不在站內展開，改導讀呈現，符合 repo 理解與防禦定位。

## 逃逸技法的共同目標

接續 [Ch 29](./29-living-in-the-cage.md)、[Ch 30](./30-external-pointer-tables.md)：所有逃逸技法的共同目標是同一個——**從「cage 內任意讀寫」跨到「cage 外能力」**（取得 cage 外的真實位址讀寫、或控制流劫持所需的 cage 外目標）。差別在它們攻擊**哪個跨 cage 的機制**。

```
  cage 內全權 ──(攻擊某個跨 cage 機制)──▶ cage 外能力 → renderer 全權
                        │
          技法 = 「攻擊哪個機制」的不同選擇
```

## 技法類型地圖（概念）

以下是方向分類，不是操作手冊；每類指向對應的機制章與公開研究：

**(1) 攻擊 external pointer table（Ch 30）**：EPT 是對外唯一受控通道，它的實作缺陷（index/tag 驗證、handle 偽造、生命週期）是最直接的逃逸面。這是現代 V8 sandbox 逃逸最聚焦的方向。

**(2) 攻擊 WASM / JIT 的 cage 外行為（[Ch 32](./32-code-execution-wasm-jit.md)）**：WASM 與 JIT 涉及可執行記憶體與某些 cage 外結構，是取得 cage 外程式碼執行的經典方向。

**(3) 尋找未納入 sandbox 保護的對外路徑**：某些結構或新功能若仍以裸指標引用 cage 外、或被 cage 內資料信任而影響 cage 外行為，就是縫。這類和 [Ch 21](./21-maglev-attack-surface.md) 的「新程式碼/跨層不一致」精神相通——新功能常常是保護尚未補齊之處。

**(4) sandbox 實作本身的 bug**：cage 配置、EPT 管理、各種 handle 機制的實作錯誤。

一句話：**逃逸技法 = 「攻擊哪個跨 cage 機制」的不同選擇；EPT 與 WASM/JIT 是兩個最主要戰場，新功能與實作 bug 是補充面。** 共同前提都是「已有 cage 內任意讀寫」（Part 4 的產物）。

## 和防禦的對話

每一類逃逸技法，對應 sandbox 設計（Ch 28）的一個「被攻擊的假設」：

```
  技法攻 EPT          ← 挑戰「對外引用被 handle+tag 完全收束」這個假設
  技法攻 WASM/JIT     ← 挑戰「可執行記憶體/cage 外結構不受 cage 內影響」
  技法找未保護路徑     ← 挑戰「所有對外引用都已納入保護」
```

這就是攻防的對話：防禦方收束對外通道、加 tag、把更多路徑納入保護；攻擊方找尚未收束、尚未加 tag、尚未納入的縫。理解這個對話，比記住任何單一技法更持久——因為技法會隨 V8 演進而變，但「攻擊 sandbox 的哪個假設」這個框架不變。

## 自我檢核

- [ ] 能說出所有逃逸技法的共同目標（cage 內 → cage 外）與共同前提（已有 cage 內 AAR/AAW）。
- [ ] 能列出逃逸技法的主要類型，各攻擊哪個跨 cage 機制。
- [ ] 能把每類技法對應到它挑戰的 sandbox 設計假設（Ch 28）。
- [ ] 能解釋為什麼「新功能」常是逃逸縫（連 Ch 21）。

## 延伸閱讀（技法細節在這裡學）

- **[The V8 Sandbox（docs/sandbox.md）](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/docs/sandbox.md)**
  - **讀哪裡**：各對外機制與其保護——反推逃逸面。
  - **前提**：Ch 28、Ch 30。
- **[V8 sandbox escape 系列分析（Project Zero / 研究者）](https://googleprojectzero.blogspot.com/)**
  - **讀哪裡**：各類逃逸技法的真實案例。
  - **前提**：本章 + Ch 30。
- **[近年公開 V8 sandbox escape writeup（搜 "V8 sandbox escape 2023/2024"）](https://saelo.github.io/)**
  - **讀哪裡**：最新技法——因 sandbox 演進快，追最新勝過讀舊的。
  - **前提**：本章 + Ch 29、Ch 30。

逃逸技法裡最常通向程式碼執行的一條是 WASM/JIT。下一章（導讀）單獨定位它。

→ [Ch 32 WASM/JIT 與程式碼執行（導讀）](./32-code-execution-wasm-jit.md)
