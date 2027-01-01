# Ch 39 — 銜接：從 renderer sandbox 到 OS

> **目標**：把這門課的終點和更大的圖景接起來。全課聚焦**牆①（V8 heap sandbox）內外、renderer 內**的利用；真實的完整鏈還要翻過**牆②（OS process sandbox）**才碰得到作業系統。這章說明兩道牆的分工、renderer RCE 之後接下來要做什麼、以及為什麼那一段屬於本 repo 的 `kernel_pwn` 課而非這裡——給你一張清楚的「我在哪、下一步去哪」地圖。

> **環境**：概念與銜接章，不涉實作。

## 為什麼需要這個？

你從 Ch 1 就被告知這門課有明確邊界：**只到 renderer 內**。走到這裡，你已經理解了「bug → 原語 → 任意讀寫 → （牆①）V8 heap sandbox 的設計與其逃逸面」。但如果你看過真實的 Pwn2Own Chrome 全鏈，會發現「拿到 renderer 任意讀寫」甚至「逃出 V8 heap sandbox」都還**不是終點**——你人還關在 Chrome 的 **renderer process** 裡，外面還有一道 OS 層的 process sandbox（牆②）把你和作業系統隔開。

這章的作用是**定位**：讓你清楚看到自己學完的這段在整條鏈的哪個位置、剩下的那段長什麼樣、以及為什麼那段的心法在 `kernel_pwn` 課而不在這裡。沒有這張地圖，你容易誤以為「V8 利用 = 完整攻破瀏覽器」，或反過來低估自己已經走了多遠。定位清楚，你才知道接下來該學什麼、以及這門課的知識在真實鏈裡的確切價值。

## 先建立直覺

把完整的瀏覽器攻擊想成「連闖兩道牢房」：

```
   [ V8 heap (cage) ]  牆①：V8 heap sandbox（本課 Part 5 的目標）
        │ 逃出 cage，拿到 renderer process 內的全權讀寫/執行
        ▼
   [ renderer process ]  ← 你現在在這裡（本課終點）
        │ 牆②：OS process sandbox（seccomp-bpf / AppContainer / ...）
        │ 把 renderer 關住：能做的 syscall 被限制、碰不到大部分 OS 資源
        ▼
   [ OS / 其他 process / kernel ]  ← 要再一個 bug（通常打 kernel / broker）才碰得到
```

一句話直覺：**本課帶你走完「牆①內外」——從 bug 到逃出 V8 heap sandbox、拿到 renderer 內全權。但 renderer 本身還被牆②（OS sandbox）關著，翻過牆②要另一類 bug（kernel/IPC/broker），那是 kernel_pwn 的地盤。**

> 回看 [Ch 1](./01-attack-surface-overview.md) 的兩道牆模型。那時你還沒有細節；現在你走完了牆①的全部，這章把牆②的輪廓補上並交棒。

## 兩道牆的分工

| | 牆①：V8 heap sandbox | 牆②：OS process sandbox |
|---|---|---|
| 在哪 | renderer **內**（軟體層，V8 自己的機制） | renderer **外**（OS 層，核心強制） |
| 擋什麼 | cage 內腐敗 → 擴散到整個 renderer 位址空間 | renderer → 作業系統 / 其他 process |
| 本課涵蓋 | **是**（Ch 28–33 的目標） | **否**（輪廓在本章，心法在 kernel_pwn） |
| 翻牆要什麼 | V8 heap sandbox 逃逸（EPT bug 等） | 另一個 bug：kernel LPE、IPC/broker 邏輯 bug |
| 翻牆後在哪 | renderer process 全權 | OS / kernel 層 |

關鍵澄清：**「逃出 V8 heap sandbox（牆①）」≠「逃出 Chrome sandbox（牆②）」**。前者讓你從 cage 擴到整個 renderer 進程；後者讓你從 renderer 進程逃到 OS。兩者是不同的牆、要不同的 bug。很多初學者把這兩個「sandbox escape」混為一談——本課反覆強調的區分，在這裡做最後釐清。

## 牆②之後：那段屬於 kernel_pwn

翻過牆② 通常走兩條路（**輪廓介紹，細節在 kernel_pwn**）：

**(1) 打 kernel（本地提權 LPE）**：renderer 雖被 sandbox，但它仍能呼叫**一部分** syscall（seccomp 允許的那些）。這些允許的 syscall 構成 kernel 的攻擊面——一個 kernel bug（透過允許的 syscall 觸發）能讓你從 renderer 直接提權到 kernel，繞過整個 process sandbox。**這正是本 repo `kernel_pwn` 課的主題**：syscall 邊界、slab、UAF、提權原語、繞過 SMEP/SMAP/KASLR/CFI……那一整套。

**(2) 打 broker / IPC（邏輯逃逸）**：Chrome 的 renderer 透過 IPC（Mojo）和更高權限的 **browser process（broker）**溝通。broker 幫 renderer 做它自己不被允許做的事（開檔、網路……）。如果 broker 的 IPC 處理有邏輯 bug（信任了 renderer 不該信任的輸入），就能不碰 kernel 而逃出 sandbox。這偏邏輯漏洞，和 DEVCORE 那類企業/瀏覽器邏輯鏈的味道相近。

```
   renderer（被 sandbox）
      ├─ 允許的 syscall ──▶ kernel 攻擊面 ──(kernel bug)──▶ 提權  [kernel_pwn 課]
      └─ Mojo IPC ──▶ browser process (broker) ──(IPC 邏輯 bug)──▶ 逃逸
```

## 底層機制：為什麼本課在這裡收手

這是刻意的範圍設計（Ch 1、課程 scope 就定了），原因：

1. **深度**：V8 內部（物件模型、JIT、heap sandbox）本身就夠一門厚課。硬塞 kernel/IPC 會兩邊都講不深。
2. **心法歸屬**：牆②之後是**作業系統/核心**的世界——syscall、slab、記憶體管理、提權，這些的心法是 `kernel_pwn` 的核心能力，和 V8 內部是**不同的知識體系**。重複造輪子不如交棒。
3. **真實分工**：職業全鏈往往也是**不同專長的人/階段**：JS 引擎研究者負責 renderer RCE，kernel/sandbox 研究者負責逃逸。本課培養前者，`kernel_pwn` 培養後者。

所以：**本課的產物（renderer 內任意讀寫/執行、或逃出 V8 heap sandbox）正是牆②攻擊的起點**。你帶著這個能力去 `kernel_pwn`，兩門課就接成完整的一條鏈。

## 對比與取捨

| 能力 | 本課（browser_v8_pwn） | kernel_pwn |
|---|---|---|
| 核心對象 | V8 內部、JIT、heap sandbox | Linux kernel、syscall、slab |
| 典型 bug | 型別混淆、JIT typer、UAF | kernel UAF、OOB、race、邏輯 |
| 終點 | renderer 內全權 / 逃 V8 sandbox | kernel 提權 / 逃 OS sandbox |
| 牆 | 牆① | 牆② |

本質：兩門課各自深耕一道牆，**在 renderer process 這個交界點交棒**。本課不碰牆②不是缺漏，是讓每門課都能講到夠深的刻意切分。

## 踩雷集錦

1. **把「逃 V8 sandbox」當成「逃 Chrome sandbox」**：兩道不同的牆、不同的 bug。逃出 cage 你還在 renderer 進程裡，外面還有 OS sandbox。這是全課最該記牢的區分。
2. **以為 renderer RCE = 攻破電腦**：沒有。renderer 被 OS sandbox 關住，碰不到大部分系統。要再一個 bug（kernel/broker）才到 OS。
3. **以為 sandbox 讓 renderer bug 無用**：相反——renderer RCE 是全鏈的**必要第一步**，且是牆②攻擊的發射台。它價值極高，只是不是終點。
4. **低估 IPC/broker 這條路**：不是所有逃逸都打 kernel。broker 的 IPC 邏輯 bug 也能逃，且不需要 kernel 0-day。評估逃逸面兩條路都要看。
5. **以為本課沒教逃逸是漏講**：本課教了**牆①**的逃逸（Part 5）。牆②的逃逸是刻意交給 kernel_pwn 的範圍設計，不是漏講。

## 進階：再往深一層

- **seccomp-bpf 的 renderer policy**：讀 Chrome renderer 實際允許哪些 syscall，就知道 kernel 攻擊面有多大——允許越多，kernel 面越大。這是連接本課與 kernel_pwn 的具體技術點。
- **Mojo IPC 的攻擊面**：Chrome 的 IPC 框架、message 的序列化/反序列化、broker 對 renderer 輸入的信任邊界，是 IPC 逃逸的研究對象。
- **真實全鏈 writeup**：讀一篇完整的 Pwn2Own Chrome 全鏈（renderer RCE + sandbox escape），親眼看兩道牆怎麼被連續攻破、交界在哪，是把本課和 kernel_pwn 縫起來的最佳練習。
- **本 repo 的 kernel_pwn 課**：那門課的 `container-vm-escape`、`defense-detection`、提權原語章，正是牆②之後的完整心法。帶著本課能力去讀，銜接最順。

## 本章重點整理

- 完整瀏覽器攻擊要翻**兩道牆**：牆①（V8 heap sandbox，本課 Part 5 目標，在 renderer 內）、牆②（OS process sandbox，在 renderer 外，本課**不涵蓋**）。
- 「逃 V8 heap sandbox」≠「逃 Chrome sandbox」：前者擴到整個 renderer 進程，後者逃到 OS——不同牆、不同 bug。
- 牆②之後兩條路：打 **kernel**（透過 renderer 被允許的 syscall 提權，`kernel_pwn` 主題）或打 **broker/IPC**（Mojo 邏輯 bug 邏輯逃逸）。
- 本課產物（renderer 全權 / 逃 V8 sandbox）正是牆②攻擊的**起點**；在 renderer process 這個交界點與 `kernel_pwn` 交棒，兩門課接成完整鏈。

## 自我檢核

- [ ] 能清楚畫出兩道牆、說出各在哪、各擋什麼、各要什麼 bug 才翻得過。
- [ ] 不看筆記，能解釋「逃 V8 sandbox」和「逃 Chrome sandbox」為什麼是兩回事。
- [ ] 能說出牆②之後的兩條路（kernel / broker-IPC）各是什麼、差別在哪。
- [ ] 能說明為什麼本課在 renderer 收手是刻意設計，以及本課能力如何接上 kernel_pwn。

## 延伸閱讀

### 官方 / 設計

- **[Chrome Sandbox 設計（design docs）](https://chromium.googlesource.com/chromium/src/+/HEAD/docs/design/sandbox.md)**
  - **讀哪裡**：renderer sandbox 的 OS 層實作（seccomp/AppContainer）與 broker 架構。
  - **和本章關聯**：牆②的權威第一手；理解 renderer 被怎麼關住。
  - **前提**：本章 + Ch 1。

- **[Mojo IPC 文件](https://chromium.googlesource.com/chromium/src/+/HEAD/mojo/README.md)**
  - **讀哪裡**：IPC 模型與 renderer↔browser 的信任邊界。
  - **學到什麼**：IPC 逃逸這條路的技術基礎。
  - **前提**：本章。

### 技術文章 / 本 repo

- **[Pwn2Own Chrome 全鏈 writeup（搜 "Chrome full chain Pwn2Own"）](https://github.blog/security/)**
  - **這篇說什麼**：renderer RCE + sandbox escape 的完整兩牆鏈。
  - **讀哪裡**：兩道牆的交界與逃逸那段。
  - **為什麼值得讀**：親眼看本課終點如何接上牆②，把兩門課縫起來。
  - **前提**：全課 + 基本 sandbox 概念。

- **本 repo `kernel_pwn` 課（`../kernel_pwn/README.md`）**
  - **這門課教什麼**：牆②之後的完整心法——Linux kernel exploitation、syscall 邊界、提權、容器/VM 逃逸、防禦偵測。
  - **讀哪裡**：從它的環境與全貌章開始；帶著本課的 renderer 能力讀銜接最順。
  - **前提**：本課 + C/系統程式基礎。

你已經知道自己在整張地圖的哪裡、下一站去哪。最後一章把「持續精進」制度化——給你一套研究流程與一張長期資源地圖，讓這門課結束後你能自己走下去。

→ [Ch 40 研究流程與資源地圖](./40-research-workflow-resources.md)
