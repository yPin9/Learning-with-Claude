# Ch 33 — 真實逃逸研究導讀

> **目標**：用一篇（或數篇）**公開的真實 V8 heap sandbox escape 研究**，把 Part 5 的概念（cage 內處境、EPT、逃逸技法、WASM/JIT）串成一個完整案例的**閱讀指引**——你要能帶著 Part 5 的框架去讀一篇真實逃逸 writeup，看懂它每一步攻擊了哪個機制。本章為**導讀頁**，提供閱讀框架與資源，不複述或重建逃逸步驟。

> **關於這一章**：真實逃逸的逐步技法本課不在站內重建（可直接用於建構利用）；本章提供的是**怎麼讀一篇公開逃逸研究**的框架與指引，實作細節在那些 writeup 本身（它們在正當研究脈絡下發表）。符合 repo 理解與防禦定位。

## 為什麼用「導讀」而非「拆解」

Part 2/3 的 CVE 拆解章（Ch 14/20/22）是對**歷史 bug 的成因分析**，重在機制。但 sandbox escape 的完整 writeup 往往是**可直接操作的逃逸步驟**——這類內容本課不在站內重建。取而代之，本章教你**怎麼讀**這些公開研究：帶著 Part 5 的框架，把 writeup 的每一步對應到「它攻擊了哪個跨 cage 機制」。這樣你從 writeup 學到的是**理解**，而你的理解框架來自本課。

## 讀一篇 sandbox escape writeup 的框架

拿到一篇真實逃逸研究，用這張框架逐步對應（這是本章的核心交付——一套閱讀方法）：

```
  1. 起點確認：作者從什麼能力出發？
     多半是「已有 cage 內任意讀寫」（Part 4 的產物，Ch 25）——確認它是起點不是結果。
  2. 攻擊的機制：這篇逃逸攻的是哪個跨 cage 機制？
     EPT（Ch 30）？WASM/JIT（Ch 32）？未保護路徑？sandbox 實作 bug？（Ch 31 的分類）
  3. 跨 cage 的那一跳：具體哪一步讓能力從「cage 內」變成「cage 外」？
     這是 writeup 的高潮，對應 Ch 29 的「住在 cage 裡 → 逃出」。
  4. 挑戰的假設：這篇攻破了 sandbox 設計（Ch 28）的哪個假設？
     「對外引用被完全收束」？「tag 檢查無縫」？「所有路徑都納入保護」？
  5. 之後：拿到 cage 外能力後，writeup 怎麼走向控制流 / 程式碼執行？
     （若 writeup 繼續到牆②/OS，那部分對應 Ch 39 / kernel_pwn）
  6. 緩解與時效：這個逃逸針對哪個版本？對應的 patch 補了什麼？（連 Ch 37、Ch 38）
```

一句話：**本章給你的不是某個逃逸的步驟，是「讀任何逃逸 writeup 都能用的對應框架」——把每一步映射到 Part 5 的機制與 Ch 28 的設計假設。** 框架不隨 V8 演進而過時，單一技法會。

## 怎麼選 writeup 來讀

sandbox escape 是 V8 相對新的攻防前沿（heap sandbox 近年才成熟），好的公開研究集中在少數來源：

```
  Project Zero       最高品質的 V8 sandbox 分析與逃逸研究
  saelo / 頂級研究者  sandbox 設計者視角與逃逸
  Pwn2Own 冠軍隊     真實全鏈裡的 sandbox escape 段
  v8CTF 的 escape 題  官方挑戰，常針對 sandbox
```

因為這塊演進快，**追最新勝過讀舊的**——一篇兩年前的逃逸可能攻的是已被補強的機制。讀之前先確認它針對的 V8 版本與當時的 sandbox 狀態（Ch 27 開/關壓縮、Ch 28 sandbox 成熟度）。

## 自我檢核

- [ ] 能說出「為什麼本章用導讀而非像 Ch 14/20/22 那樣拆解」。
- [ ] 能複述讀一篇 sandbox escape writeup 的六步對應框架。
- [ ] 拿到一篇真實逃逸研究，我能指出它攻的是哪個跨 cage 機制、挑戰了哪個設計假設。
- [ ] 能說出為什麼讀 sandbox escape 要特別確認版本與 sandbox 成熟度。

## 延伸閱讀（真實研究在這裡讀）

- **[The V8 Sandbox（docs/sandbox.md）](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/docs/sandbox.md)**
  - **讀哪裡**：威脅模型——讀任何逃逸前先建立「它要攻破什麼」的基準。
  - **前提**：Ch 28、Ch 30。
- **[Project Zero: V8 sandbox 相關研究](https://googleprojectzero.blogspot.com/)**
  - **讀哪裡**：V8 sandbox 的分析與逃逸文章。
  - **為什麼值得讀**：最高品質，帶著本章框架讀收穫最大。
  - **前提**：全 Part 5。
- **[近年公開 V8 sandbox escape writeup / Pwn2Own 隊 writeup](https://saelo.github.io/)**
  - **讀哪裡**：完整逃逸鏈——用六步框架逐段對應。
  - **為什麼值得讀**：把 Part 5 概念落到真實案例。
  - **前提**：全 Part 5；確認版本（Ch 27/28）。

Part 5 到此完整（設計、處境、EPT、技法、程式碼執行、真實研究導讀）。練習 E（導讀）讓你在規劃層面把逃逸思路走一遍，然後 final project 整合全課。

→ [練習 E — 逃逸規劃（導讀）](./practice-e-sandbox-escape-planning.md)
