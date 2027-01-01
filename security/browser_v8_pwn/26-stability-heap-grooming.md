# Ch 26 — 穩定性與 heap grooming（導讀）

> **目標**：理解**概念上**為什麼利用的成敗很大程度取決於「heap 佈局可不可控」，以及 **heap grooming（堆佈局整形）**的核心思路——如何讓目標物件落到你要的相鄰位置、讓 reclaim 可靠、避開 GC 把佈局打亂。本章為**導讀頁**，建立概念，實作指向公開 writeup。

> **關於這一章**：grooming 的具體操作序列（可直接用於建構利用）本課不在站內展開，改導讀呈現，符合 repo 理解與防禦定位。

## 為什麼穩定性是成敗關鍵

前面幾章（導讀）的每一步都有一個隱含前提：「相鄰的剛好是我要的物件」「reclaim 進來的剛好是我控制的東西」。但 heap 不會自動配合——物件配置在哪、哪塊記憶體被重用、GC 什麼時候搬東西，**預設是你無法控制的**。一個理論上可行的 bug，若佈局不可控，實戰裡可能 100 次只成功 1 次，甚至直接 crash。

**heap grooming 就是把「碰運氣」變成「高機率可靠」的功夫**。職業利用和 PoC 的差距，一大半在這裡：PoC 證明 bug 存在，grooming 讓它穩定可用。這也是為什麼同一個 bug，有人說「不可利用」、有人做出穩定 exploit——差在佈局控制。

## 核心思路（概念）

grooming 利用的是 V8 配置器**可預測的規律**（[Ch 8](./08-gc-and-exploitation.md) 的 GC 與 size class）：

```
  規律一：同大小物件走同一 size class / free list
     → 想讓 A 和 B 相鄰：連續配置一堆同大小物件，再在中間挖洞、放 A、放 B
  規律二：剛 free 的 slot 傾向被下一個同大小配置重用
     → 想 reclaim：free 掉目標後，立刻配置同大小的受控物件去佔位
  規律三：young 區物件會被 GC 搬（位址不穩）
     → 想要穩定位址：設法讓關鍵物件晉升 old space，或在無 GC 的連續步驟內用完
```

一句話：**grooming = 利用配置器「同大小走同 free list、剛 free 傾向被重用」的規律，主動把 heap 排成你要的樣子（相鄰、可 reclaim、位址穩定），把利用從碰運氣變成高機率。**

## 常見手法（概念層）

- **噴射（spray）+ 挖洞（poke holes）**：先大量配置同大小物件填滿區域，再釋放特定幾個造出可預測的洞，讓目標落進去。
- **控制 reclaim**：free 目標後立即配置受控同大小物件佔回那塊（UAF 的關鍵，[Ch 11](./11-uaf-arraybuffer.md)）。
- **晉升求穩**：多撐幾次 GC 或用大物件直接進 old space，換取不被 Scavenger 搬動的穩定位址。
- **避開 GC**：把需要穩定佈局的關鍵操作擠在「不觸發 GC」的連續步驟裡，別讓一次 scavenge 打亂你剛排好的一切。

## 自我檢核

- [ ] 能解釋為什麼「佈局可控」決定一個 bug 是「不可利用」還是「穩定 exploit」。
- [ ] 能說出 grooming 依賴的三個配置器規律（size class、reclaim 傾向、GC 搬移）。
- [ ] 能說出「噴射+挖洞」和「控制 reclaim」各解決什麼問題。
- [ ] 能說出為什麼有時要讓物件晉升 old space、為什麼要避開 GC。

## 延伸閱讀（實作在這裡學）

- **[Trash talk: the Orinoco garbage collector](https://v8.dev/blog/trash-talk)** — v8.dev
  - **讀哪裡**：分代、size class、晉升那幾節——grooming 規律的機制根。
  - **前提**：Ch 8。
- **[Attacking JavaScript Engines (Phrack 70:9)](http://www.phrack.org/papers/attacking_javascript_engines.html)** — saelo
  - **讀哪裡**：heap spray/grooming 與 reclaim 的通用心法。
  - **前提**：Ch 11。
- **[各家 Pwn2Own / CTF V8 writeup 的 grooming 段](https://saelo.github.io/)**
  - **讀哪裡**：真實利用怎麼排佈局、怎麼量化可靠度。
  - **前提**：本章 + Ch 8、Ch 11。

佈局穩了，還有一個 V8 特有的環境因素要處理——pointer compression 的 cage。下一章（導讀）談它對原語的影響。

→ [Ch 27 pointer compression 下的利用（導讀）](./27-pointer-compression-exploit.md)
