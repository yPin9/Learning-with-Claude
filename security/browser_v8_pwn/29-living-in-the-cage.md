# Ch 29 — living in the cage（導讀）

> **目標**：理解在開啟 heap sandbox 的現代 V8 裡，一個「cage 內任意讀寫」的攻擊者**能做什麼、不能做什麼**——為什麼拿到 cage 內 AAR/AAW 只是「住進了 cage」而非逃出，以及這如何定義 Part 5 逃逸的起點。本章為**導讀頁**，建立概念定位，實作與逃逸細節指向公開研究。

> **關於這一章**：sandbox 下的利用狀態與逃逸操作（可直接用於建構利用）本課不在站內展開，改導讀呈現，符合 repo 理解與防禦定位。

## 「住在 cage 裡」是什麼狀態

接續 [Ch 28](./28-v8-sandbox-design.md)：sandbox **假設**你已經有 cage 內任意讀寫（[Ch 25](./25-arbitrary-rw.md) 的產物），它要擋的是這個能力**跨出 cage**。所以現代 V8 利用走到 Part 4 的終點時，你的處境是：

```
  cage 內（你現在的全權範圍）
  ├─ 能讀寫 cage 內任何物件、任何欄位（Map、length、elements、property...）
  ├─ 能偽造 cage 內物件、改 cage 內指標（但它們只能指 cage 內）
  └─ 碰不到：cage 外的 C++ 物件、函式指標、vtable、裸 backing store、
             return address、JIT code —— 這些才是控制流劫持的目標
```

一句話：**「住在 cage 裡」= 你是 cage 內的王，但 cage 外的世界（控制流所需的一切）你碰不到。逃逸 = 找一個能跨出這堵牆的特定機制。** 這重新定義了 Part 5 的目標：不是「取得更強的 cage 內讀寫」（你已經有了），是「跨出 cage」。

## 為什麼 cage 內全權還不夠

傳統（無 sandbox）利用拿到任意讀寫後，下一步是「找個函式指標 / vtable / return address 覆蓋掉 → 劫持控制流 → ROP / shellcode」。但在 cage 內：

```
  函式指標、vtable、return address、JIT code 入口 —— 都在 cage 外
  你的 cage 內任意讀寫碰不到它們（32-bit 指標限 cage 內，Ch 3/27）
  → 傳統「覆蓋函式指標劫持控制流」的路被 sandbox 切斷
```

這正是 sandbox 的設計意圖生效的地方（Ch 28）：它不阻止你在 cage 內為所欲為，它把「為所欲為」和「控制流劫持所需的 cage 外目標」隔開。於是逃逸必須攻擊**連接 cage 內外的那些特定機制**——最主要的就是 external pointer table（[Ch 30](./30-external-pointer-tables.md)）。

## 逃逸面在哪（概念地圖）

Part 5 後續章（導讀）會指向這些方向的公開研究：

```
  cage 內全權
     │ 逃逸面（跨出 cage 的機制）：
     ├─ external pointer table 的 bug（Ch 30）：EPT 是對外唯一通道，它的缺陷 = 牆的縫
     ├─ 沒走 EPT 的對外路徑：某些結構若仍存裸外部指標或被信任
     ├─ cage 外但被 cage 內資料影響的行為：WASM/JIT（Ch 32）等
     └─ sandbox 實作本身的 bug
```

這張地圖的重點是：**逃逸 bug 和 Part 2–4 的 bug 不同類**。Part 2–4 找的是「能在 cage 內任意讀寫的 bug」；Part 5 找的是「能跨出 cage 約束的機制缺陷」——通常在 EPT、WASM、或 sandbox 的實作邊界。

## 自我檢核

- [ ] 能描述「住在 cage 裡」的攻擊者能做什麼、碰不到什麼。
- [ ] 能解釋為什麼 cage 內全權也無法走「傳統覆蓋函式指標劫持控制流」的路。
- [ ] 能說出 Part 5 逃逸的目標為什麼是「跨出 cage」而非「更強的 cage 內讀寫」。
- [ ] 能說出逃逸 bug 和 Part 2–4 的 bug 為什麼不同類。

## 延伸閱讀（實作/逃逸細節在這裡學）

- **[The V8 Sandbox（docs/sandbox.md）](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/docs/sandbox.md)**
  - **讀哪裡**：威脅模型與「cage 內已失守」假設——本章處境的權威定義。
  - **前提**：Ch 28。
- **[V8 heap sandbox 逃逸相關 Project Zero / 研究者分析](https://googleprojectzero.blogspot.com/)**
  - **讀哪裡**：cage 內能力的限制與逃逸思路。
  - **前提**：本章 + Ch 28、Ch 30。
- **[近年 V8 sandbox escape writeup（搜 "V8 sandbox escape"）](https://saelo.github.io/)**
  - **讀哪裡**：真實逃逸鏈怎麼從 cage 內走到 cage 外。
  - **前提**：本章 + Ch 30。

cage 內外的唯一受控通道是 external pointer table。下一章（導讀）定位它是什麼、為什麼是逃逸的核心對象。

→ [Ch 30 external pointer table（導讀）](./30-external-pointer-tables.md)
