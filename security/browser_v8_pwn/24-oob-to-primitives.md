# Ch 24 — 從 OOB 到原語（導讀）

> **目標**：理解**概念上**怎麼把 Part 2/3 得到的各種初始 bug（OOB array、型別混淆）轉成 [Ch 23](./23-addrof-fakeobj.md) 的 addrof/fakeobj 樞紐——「相對能力 → 絕對能力」這一跳的核心思路。本章為**導讀頁**，建立概念與判斷，實作細節指向公開 writeup。

> **關於這一章**：原語構造的逐步實作（可直接用於建構利用）本課不在站內展開，改以導讀呈現，實作交給下面的公開 writeup，符合本 repo 理解與防禦的定位。

## 核心思路：相對 → 絕對

[Ch 10](./10-oob-elements.md) 說過，OOB 給你的是**相對**能力（相對某 backing store 的界外讀寫）；利用要的是**絕對**能力（任意位址）。從相對到絕對的標準跳法，概念上是「讓兩個可控物件在 heap 上相鄰，用一個的 OOB 去讀/改另一個的 metadata」：

```
  [ 可 OOB 的 double array ][ 相鄰的物件 / TypedArray：Map | length | elements/backing_store ]
         │ OOB 讀相鄰的指標位元（當 double）── ≈ addrof
         │ OOB 改相鄰的 length ── 把小 OOB 變大 OOB
         │ OOB 改相鄰的 backing_store 指標 ── ≈ 任意讀寫（Ch 25）
```

一句話：**把 Part 2/3 的狹窄 bug，透過「安排相鄰物件 + 用 OOB 讀/改其 metadata」，兌換成 addrof/fakeobj 與任意讀寫。** 這一跳的可靠性取決於「能不能讓目標物件落在你要的相鄰位置」——那是 heap grooming（[Ch 26](./26-stability-heap-grooming.md)）。

## 不同初始 bug 的共同出海口

- **OOB on double array**：最直接——界外讀相鄰指標（addrof 雛形）、界外寫相鄰 backing_store（任意寫雛形）。
- **型別混淆（double↔物件陣列）**：直接就是 addrof/fakeobj 的兩個方向（[Ch 9](./09-type-confusion-intro.md)）。
- **UAF（[Ch 11](./11-uaf-arraybuffer.md)）**：reclaim 進受控物件後，懸空引用按錯型別解讀 ≈ 型別混淆 → 同樣通向這對原語。

共同點：**無論起點是哪類 bug，大家都往「做出 addrof/fakeobj，再做出任意讀寫」這個出海口匯流**（Ch 9 對比表早已預告）。這就是為什麼這對原語是通用中繼站。

## 自我檢核

- [ ] 能解釋「相對 OOB → 絕對任意讀寫」為什麼需要「相鄰物件」這一跳。
- [ ] 能說出 OOB array / 型別混淆 / UAF 三種起點各怎麼通向 addrof/fakeobj。
- [ ] 能說出這一跳的可靠性為什麼取決於 heap grooming。

## 延伸閱讀（實作在這裡學）

- **[Exploiting the Math.expm1 typing bug in V8](https://abiondo.me/2019/01/02/exploiting-math-expm1-v8/)** — Andrea Biondo
  - **讀哪裡**：OOB array → addrof → 任意讀寫那段，正是本章「相對→絕對」的落地。
  - **前提**：Ch 10、Ch 19、Ch 23。
- **[Attacking JavaScript Engines (Phrack 70:9)](http://www.phrack.org/papers/attacking_javascript_engines.html)** — saelo
  - **讀哪裡**：型別混淆 → 原語的通用構造。
  - **前提**：Ch 9、Ch 23。
- **[browser-pwn 筆記系列](https://daniellimws.github.io/notes/browser-pwn/)** — Daniel Lim
  - **讀哪裡**：OOB → 原語的 gdb 實作視角。
  - **前提**：Ch 0、Ch 23。

有了 addrof/fakeobj，下一步（導讀）是把它們鍛成最終的任意讀寫原語。

→ [Ch 25 任意讀寫原語（導讀）](./25-arbitrary-rw.md)
