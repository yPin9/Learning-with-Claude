# Ch 30 — external pointer table（導讀）

> **目標**：理解 **external pointer table（EPT）**這個 heap sandbox 的關鍵機制——它如何把「cage 內物件引用 cage 外東西」從裸指標改成受控的 handle（index + type tag）查表，為什麼它既是防禦支柱也是逃逸的核心對象。本章為**導讀頁**，建立機制理解，逃逸細節指向公開研究。

> **關於這一章**：EPT 相關逃逸的操作細節（可直接用於建構利用）本課不在站內展開，改導讀呈現。EPT 的**防禦設計**本章正常講解（它是一個防禦機制）；逃逸實作交給公開 writeup，符合 repo 理解與防禦定位。

## EPT 是什麼（機制）

[Ch 28](./28-v8-sandbox-design.md) 說過問題：V8 必須引用 cage 外的東西（最重要是 ArrayBuffer 的 backing store，[Ch 7](./07-arraybuffer-typedarray.md)），但若裸存 64-bit 外部指標在 cage 內物件裡，改寫它就能指向 cage 外任意處、牆就破了。EPT 是這個問題的解法：

```
  不存裸指標，存一個 handle：
  cage 內物件：external_pointer = handle（index + type tag），而非 64-bit 位址
                     │ 存取時：用 index 查表 + 驗 type tag
  EPT（cage 外、受保護）：
     [0] → 真實 64-bit 外部位址 A（+ 型別 tag）
     [1] → 真實 64-bit 外部位址 B（+ 型別 tag）
     [index] → ...
```

一句話：**EPT 把「cage 內物件指向 cage 外」從『裸指標隨便改』變成『只能改 index、查表時還驗型別 tag』。對外引用被收束成一條受控、帶型別檢查的間接通道——這是牆①唯一的合法對外出口。**

## 為什麼它同時是防禦支柱與逃逸核心

**防禦面**：就算你在 cage 內改寫一個物件的 external_pointer 欄位，你只能把它改成「EPT 的另一個 index」——你**不能**把它改成「cage 外任意位址」（那個位址在表裡，不在你能寫的 cage 內）。而且 type tag 讓你不能把一個 ArrayBuffer 的 handle 當成別型別用（type confusion 跨不過 tag 檢查）。這把 Ch 25 那種「改 backing_store 指標 = 跨進程任意讀寫」的傳統路**切斷**了——在 EPT 下，你改的是 index，碰不到任意 cage 外位址。

**逃逸核心面**：正因為 EPT 是對外的唯一通道，**它的缺陷就是牆的縫**。概念上的逃逸方向（細節見公開研究）：

```
  - EPT 本身的實作 bug（index 驗證、tag 檢查、表的生命週期）
  - 能偽造/控制一個有效 handle，使其指向 EPT 中對你有利的條目
  - type tag 檢查的缺口，讓某型別的 handle 被當另一型別用
  - 某些尚未納入 EPT 保護的對外引用路徑
```

一句話：**EPT 把對外引用收束成一個點，這既讓防禦可以集中加固這個點，也讓攻擊者知道『要逃，就攻這個點』。牆越收束，攻防越聚焦在 EPT 上。**

## 在逃逸鏈的位置

```
  cage 內任意讀寫（Ch 25）→ 住在 cage 裡（Ch 29）
       │ 逃逸：攻擊 EPT（本章）或其他跨 cage 機制
       ▼
  取得 cage 外能力 → renderer 進程全權 → （牆②，kernel_pwn，Ch 39）
```

EPT 是「cage 內 → cage 外」這一步最主要的戰場。理解它的設計（防禦）與它作為唯一通道的地位（逃逸聚焦點），就理解了現代 V8 sandbox 攻防的核心。

## 自我檢核

- [ ] 能解釋 EPT 把「裸外部指標」換成「handle 查表」的機制，以及 index + type tag 各擋什麼。
- [ ] 能說出為什麼 EPT 切斷了「改 backing_store 指標 = 任意 cage 外讀寫」的傳統路。
- [ ] 能解釋為什麼 EPT 同時是防禦支柱和逃逸的聚焦點。
- [ ] 能把 EPT 放進「cage 內 → cage 外」逃逸這一步的正確位置。

## 延伸閱讀（逃逸細節在這裡學）

- **[The V8 Sandbox（docs/sandbox.md）](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/docs/sandbox.md)**
  - **讀哪裡**：external pointer / EPT 的設計與型別 tag 那幾節。
  - **學到什麼**：EPT 機制的權威第一手（防禦設計）。
  - **前提**：Ch 28。
- **[V8 EPT / sandbox escape 相關 Project Zero 分析](https://googleprojectzero.blogspot.com/)**
  - **讀哪裡**：涉及 EPT 弱點與逃逸思路的段落。
  - **前提**：本章 + Ch 29。
- **[近年 V8 sandbox escape writeup（搜 "V8 external pointer table escape"）](https://saelo.github.io/)**
  - **讀哪裡**：真實逃逸怎麼攻 EPT / 跨 cage 機制。
  - **前提**：本章 + Ch 29。

機制與逃逸核心定位好了。下一章（導讀）把 sandbox 逃逸的各類技法做一個概念總覽。

→ [Ch 31 sandbox 逃逸技法（導讀）](./31-sandbox-escape-techniques.md)
