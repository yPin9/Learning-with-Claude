# Ch 25 — 任意讀寫原語（導讀）

> **目標**：理解**概念上**怎麼把 [Ch 23](./23-addrof-fakeobj.md) 的 addrof/fakeobj 鍛成穩定的**任意讀寫（arbitrary read/write, AAR/AAW）**——以及為什麼「一個 backing store 指標受你控制的 TypedArray」是這個能力的標準載體。本章為**導讀頁**，建立概念，實作指向公開 writeup。

> **關於這一章**：AAR/AAW 原語的逐步構造（可直接用於建構利用）本課不在站內展開，改導讀呈現，符合 repo 理解與防禦定位。

## 核心：受控 backing store 的 TypedArray

回顧 [Ch 7](./07-arraybuffer-typedarray.md)：TypedArray 的資料在**堆外**，由一個 **external pointer（backing store / external_pointer）**指向，完整 64-bit、跳出 cage。於是標準的任意讀寫長這樣：

```
  若你能讓一個 TypedArray 的 backing_store 指標 = 任意位址 P：
     讀 ta[i] ──▶ 讀 P + i*elemsize 處的記憶體   （任意讀）
     寫 ta[i] ──▶ 寫 P + i*elemsize 處的記憶體   （任意寫）
  改變 backing_store 指標 ──▶ 移動讀寫窗口到任意位址
```

一句話：**任意讀寫 = 一個「backing store 指標可被你隨意改寫」的 TypedArray。改它的指標 = 移動讀寫窗口；讀/寫它的元素 = 讀/寫該位址。** 這是 V8 利用最常見的收尾形狀。

## addrof/fakeobj 怎麼鍛出它

概念上兩條常見路線（實作見 writeup）：

- **用 fakeobj 偽造一個 TypedArray**：用 fakeobj 讓引擎把一塊你控制內容的記憶體當成一個 TypedArray 物件，其中 backing_store 欄位由你擺 → 直接得到受控窗口。
- **用 addrof + OOB 改真 TypedArray 的 backing_store**：洩漏一個真 TypedArray 的位址，再用既有的 OOB/寫能力改它的 backing_store 欄位。

兩條都通向同一結果：一個指標受控的 TypedArray。有了它，再把窗口移到任何想讀寫的地方（在 sandbox 下仍受 cage/EPT 約束，見 [Ch 28](./28-v8-sandbox-design.md)、[Ch 30](./30-external-pointer-tables.md)）。

## 在整條鏈的位置

```
  addrof/fakeobj（Ch 23）→ ★ 任意讀寫（本章）→ 逃 V8 heap sandbox（Part 5 導讀）
                                    │
                        （sandbox 下，裸 AAR/AAW 受 cage 限制，
                          真正「整個 renderer 的 AAR/AAW」要先逃 cage）
```

重要：**在開啟 heap sandbox 的現代 V8，一個 cage 內的「任意讀寫」其實被限制在 cage 內**（Ch 28 的設計意圖）。所以本章的 AAR/AAW 是「cage 內任意讀寫」——要變成「整個 renderer 的任意讀寫」還得跨出 cage（Part 5）。區分這點，才不會高估這個原語在現代 V8 的直接威力。

## 自我檢核

- [ ] 能解釋「受控 backing store 的 TypedArray」為什麼等於任意讀寫，以及怎麼移動窗口。
- [ ] 能說出 addrof/fakeobj 鍛出這個原語的兩條路線。
- [ ] 能說出為什麼在 sandbox 下這個「任意讀寫」其實受 cage 限制（連 Ch 28）。

## 延伸閱讀（實作在這裡學）

- **[Attacking JavaScript Engines (Phrack 70:9)](http://www.phrack.org/papers/attacking_javascript_engines.html)** — saelo
  - **讀哪裡**：從 addrof/fakeobj 到任意讀寫的收尾構造。
  - **前提**：Ch 23。
- **[Exploiting the Math.expm1 typing bug in V8](https://abiondo.me/2019/01/02/exploiting-math-expm1-v8/)** — Andrea Biondo
  - **讀哪裡**：構造受控 TypedArray 達成 AAR/AAW 那段（V8 脈絡）。
  - **前提**：Ch 23、Ch 24。
- **[V8 heap sandbox 相關 Project Zero 分析](https://googleprojectzero.blogspot.com/)**
  - **讀哪裡**：說明「cage 內 AAR/AAW ≠ 全 renderer AAR/AAW」的段落。
  - **前提**：本章 + Ch 28。

有了（cage 內的）任意讀寫，下一個現實問題是**穩定性**——怎麼讓 heap 佈局可預測、原語可靠。下一章（導讀）談 heap grooming。

→ [Ch 26 穩定性與 heap grooming（導讀）](./26-stability-heap-grooming.md)
