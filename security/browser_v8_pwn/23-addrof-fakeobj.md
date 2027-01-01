# Ch 23 — addrof 與 fakeobj（導讀）

> **目標**：理解 V8（與所有 JS 引擎）利用裡最基本的一對原語 **addrof** 與 **fakeobj** 在**概念上**是什麼、為什麼它們是通往任意讀寫的樞紐、以及在整條利用鏈裡的位置。本章為**導讀頁**：建立概念定位，並把你導向權威的公開研究去學實作細節。

> **關於這一章**：本課 Part 4/5 的原語構造與逃逸**實作**細節，因內容性質（可直接用於建構利用的步驟與程式碼），本課不在站內展開，改以導讀形式呈現——說清楚「是什麼、為什麼、在哪學」，把實作交給下面列出的權威公開 writeup（它們在正當的研究脈絡下完整討論了這些）。這與本 repo「純學術、理解與防禦」的定位一致：先把概念與判斷力建立起來，實作在你自有的受控環境對照一手研究學習。

## 這對原語是什麼（概念）

回顧 [Ch 9（型別混淆）](./09-type-confusion-intro.md) 的核心洞見：利用的威力來自「寫入時用一種型別、讀取時用另一種型別」的解讀落差。addrof 與 fakeobj 就是這個落差的兩個**方向**：

- **addrof(obj)** — 「把一個物件的位址洩漏出來」。方向是：讓引擎把一個**物件指標**的位元，以**數值（double）**的身分交給你讀出來。於是你得到那個物件在記憶體裡的位址。對應 Ch 3 的「double array 是無 tag 的 64-bit 容器」——指標的位元被當 double 讀出。
- **fakeobj(addr)** — 「把一個你控制的位址，讓引擎當成一個物件」。方向相反：讓引擎把一個**你寫入的數值**，以**物件指標**的身分去使用。於是引擎會把你指定的記憶體當成一個物件來解讀（它的 Map、欄位都由你擺）。

```
   addrof ：物件 ──(以 double 身分讀出其指標位元)──▶ 你拿到位址   （洩漏方向）
   fakeobj：位址 ──(以物件指標身分寫入)──▶ 引擎把該處當物件   （偽造方向）
```

一句話：**addrof 讓你「知道東西在哪」，fakeobj 讓你「叫引擎把任意位置當成物件」。兩個方向合起來，是把一個狹窄的型別混淆/OOB 放大成穩定任意讀寫的樞紐。**

## 為什麼它們是樞紐

單獨一個 OOB 或型別混淆（Part 2/3 的產物）通常狹窄、脆弱。addrof + fakeobj 把它轉成**結構化、可重複**的能力：

- 有了 **addrof**，你能洩漏關鍵物件的位址（破 ASLR 的 cage 內版本、知道該往哪讀寫）。
- 有了 **fakeobj**，你能偽造一個「受你控制欄位的物件」——尤其偽造一個 **backing store 指標受你控制的 TypedArray**，那幾乎直接等於任意讀寫（Ch 25 導讀）。

這就是為什麼幾乎每個 V8 利用 writeup 的中段都在「先做出 addrof/fakeobj」——它們是從「一個 bug」到「任意讀寫」的標準中繼站。saelo 的 Phrack 70:9（[Ch 34](./34-compare-javascriptcore.md) 延伸閱讀）正是這對原語的詞彙來源。

## 在整條鏈的位置

```
  bug（Part 2/3）→ 狹窄原語（OOB / 型別混淆）
       │
   ★ addrof + fakeobj（本章概念）  ← 放大的樞紐
       │
   任意讀寫（Ch 25 導讀）
       │
   逃出 V8 heap sandbox（Part 5 導讀）→ renderer 全權 → （牆②，kernel_pwn）
```

本章在這個位置建立概念；它的**實作**（怎麼用一個具體 OOB 兜出這對原語、怎麼處理 pointer compression、怎麼保持穩定）在下面的公開 writeup 有完整、負責任的討論。

## 自我檢核

- [ ] 能用「解讀落差的兩個方向」解釋 addrof 和 fakeobj 各是什麼。
- [ ] 能說出為什麼這對原語是「狹窄 bug → 任意讀寫」的樞紐。
- [ ] 能說出 fakeobj 偽造一個「backing store 受控的 TypedArray」為什麼幾乎等於任意讀寫。
- [ ] 能把這對原語放進整條利用鏈的正確位置。

## 延伸閱讀（實作在這裡學）

- **[Attacking JavaScript Engines (Phrack 70:9)](http://www.phrack.org/papers/attacking_javascript_engines.html)** — saelo
  - **讀哪裡**：addrof/fakeobj 的定義與構造那幾節（以 JSC 為例，概念通用 V8）。
  - **學到什麼**：這對原語的原始、系統化說明——本領域的共同語言來源。
  - **前提**：Ch 3、Ch 9。

- **[Exploiting the Math.expm1 typing bug in V8](https://abiondo.me/2019/01/02/exploiting-math-expm1-v8/)** — Andrea Biondo
  - **讀哪裡**：從 OOB array 兜出 addrof/fakeobj 的那段（V8、pointer compression 脈絡）。
  - **學到什麼**：在真實 V8 上，這對原語怎麼從一個 typer bug 的 OOB 長出來。
  - **前提**：Ch 19、本章概念。

- **[browser-pwn 筆記系列](https://daniellimws.github.io/notes/browser-pwn/)** — Daniel Lim
  - **讀哪裡**：addrof/fakeobj 與後續原語那幾篇。
  - **學到什麼**：在自有 d8 上逐步對照記憶體的實作視角。
  - **前提**：本章 + Ch 0 環境。

概念樞紐建立了。下一章（導讀）看怎麼把 Part 2/3 的各種初始 bug（OOB、型別混淆）系統性地轉成這對原語。

→ [Ch 24 從 OOB 到原語（導讀）](./24-oob-to-primitives.md)
