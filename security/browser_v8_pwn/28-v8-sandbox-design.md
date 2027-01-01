# Ch 28 — V8 heap sandbox 的設計

> **目標**：搞懂 **V8 heap sandbox（牆①）**的設計**理念與威脅模型**——它為什麼存在、它假設什麼、它想擋什麼、它明確地**不**擋什麼。這章從防禦方/架構師的視角看這道牆的「為什麼」，是 Part 5 的地基：先懂設計意圖，後面幾章（living in the cage、external pointer table、逃逸面）才有判準。

> **環境**：概念與設計章。sandbox 的開關/覆蓋面/實作細節版本敏感且持續演進，本章講設計哲學與威脅模型，具體以你分析的 build 的 `docs/sandbox.md` 為準。

## 為什麼需要這個？

Part 1–4 你建立了一個令人不安的事實：V8 裡的記憶體安全 bug（型別混淆、JIT typer、UAF）**層出不窮、消不完**。typer 有上百條規則、JIT 投機無數假設、物件模型處處是型別邊界——V8 團隊很清楚：**在 renderer 內出現記憶體腐敗是「會發生」而非「可能發生」**。

面對這個現實，傳統思路（「把每個 bug 修掉」）注定追不上。V8 heap sandbox 是一個**心態轉變**的產物：**不再假設能防止 cage 內的腐敗，而是設計一道牆，讓腐敗的後果出不了這個 cage**。這是縱深防禦（Ch 38）在 V8 內部的體現——承認上游會失守，專注圍堵。

理解這個設計意圖至關重要，因為它決定了 Part 5 的一切：sandbox **不**試圖讓你無法在 cage 內亂寫（它假設你能），它試圖讓「cage 內亂寫」無法升級成「整個 renderer 進程的任意讀寫」。逃逸面因此不是「找個 bug 亂寫」，而是「找個能跨出 cage 邊界的特定機制」。先懂牆為什麼這樣蓋，才看得懂哪裡是它的縫。

## 先建立直覺

把 V8 heap sandbox 想成一間**透明的防爆室**：裡面的東西可以隨便爆（V8 假設 cage 內會有腐敗），但防爆室的設計目標是**爆炸的碎片飛不出去**。它不阻止室內的混亂，它阻止混亂擴散到室外（整個 renderer 的位址空間）。

```
   傳統思路：努力不讓室內出事（防每個 bug）── 追不上
   sandbox 思路：假設室內一定出事，設計讓「出事不外洩」
   ┌───────────────────────────┐
   │  V8 heap cage（防爆室）      │  ← 假設這裡會被任意讀寫腐敗
   │  所有 cage 內指標是 32-bit   │
   │  只能指向 cage 內            │
   │  指向 cage 外的 → 走 EPT     │  ← 唯一的對外通道，受控
   └───────────────────────────┘
            牆①：碎片飛不出去
   [ renderer process 其餘部分：C++ 物件、函式指標、backing store... ]
```

一句話直覺：**sandbox 不防 cage 內腐敗（假設它必然發生），它防腐敗「跨出 cage」。cage 內的指標被設計成只能指 cage 內（32-bit 壓縮，Ch 3），任何對外的引用改走受控的 external pointer table——這就是牆的全部意圖。**

## 設計支柱一：cage 讓內部指標無法指向外部

回顧 Ch 3：pointer compression 把 heap 指標壓成 32-bit，解壓 = `cage_base + 32-bit`。sandbox 把這個**本來為省記憶體的設計，重用為安全邊界**：

```
  因為 cage 內的指標都是 32-bit offset（相對 cage_base），
  就算你在 cage 內任意改寫一個指標欄位，
  它解壓後仍然只能落在 [cage_base, cage_base + 4GB) 內
  → 你改不出一個「指向 cage 外」的 cage 內指標
```

這是關鍵的第一道約束：**cage 內的腐敗，其「可達範圍」被 32-bit 壓縮天然限制在 cage 內**。你能在 cage 裡為所欲為，但碰不到 cage 外的 C++ 物件、函式指標、vtable——那些才是通往控制流劫持的高價值目標。

## 設計支柱二：對外引用走 external pointer table

但 V8 必須引用 cage 外的東西——最重要的是 **ArrayBuffer 的 backing store**（Ch 7，堆外、完整 64-bit）。如果這些指標裸存在 cage 內物件裡，那改寫它就能指向 cage 外任意處，整道牆就破了。

sandbox 的解法是 **external pointer table（EPT，Ch 30 深入）**：cage 內物件**不**存裸的 64-bit 外部指標，而是存一個 **handle（index + type tag）**；真正的 64-bit 指標放在一張 cage 外、受保護的表裡。存取時用 index 查表、驗 tag。

```
  cage 內物件：   external_pointer_handle = (index=5, tag=ArrayBuffer)
                        │ 查表
  EPT（cage 外）：  [5] → 真正的 backing store 64-bit 位址（+ 型別 tag）
```

後果：**就算你在 cage 內改寫那個 handle，你只能改成「指向 EPT 的另一個 index」，不能改成「cage 外任意位址」**。而且 tag 讓你不能把一個 ArrayBuffer handle 當成別型別用。對外通道被收束成「受控、帶型別檢查的查表」，而非「裸指標隨便改」。

## 底層機制：威脅模型——擋什麼、不擋什麼

sandbox 的威脅模型（`docs/sandbox.md` 明述）是這門課最該內化的一段：

```
  假設（承認失守）：
    攻擊者已經在 cage 內取得任意讀寫能力（型別混淆/JIT bug 的產物）

  目標（要擋的）：
    阻止「cage 內任意讀寫」升級成「整個 renderer 進程的任意讀寫 / 控制流劫持」

  明確不擋的：
    - cage 內的任何腐敗（它假設這必然發生，不試圖防）
    - 不保證 cage 內的型別/物件完整性

  因此逃逸面 =（Part 5 的主題）
    找一個能繞過「指標限 cage 內 + 對外走 EPT」這組約束的特定機制
    —— 例如 EPT 本身的 bug、某個沒走 EPT 的對外路徑、
       或 cage 內某結構被信任而能影響 cage 外的行為
```

這個「假設 cage 內已失守、只圍堵升級」的模型，是 sandbox 設計的靈魂。它也解釋了為什麼 Part 5 的逃逸 bug 和 Part 2–4 的 bug **不同類**：前者是「cage 內的任意讀寫」（已假設擁有），後者是「跨出 cage 的特定機制漏洞」。

## 對比與取捨

| | 傳統「修掉每個 bug」 | V8 heap sandbox |
|---|---|---|
| 假設 | 能防止腐敗 | 腐敗必然發生，防擴散 |
| 擋的 | 每個記憶體 bug | cage 內腐敗→cage 外的升級 |
| 面對 bug 洪流 | 追不上 | 不需追上（圍堵後果） |
| 代價 | 無盡的修補 | EPT 間接開銷、cage 內仍失守 |
| 逃逸要什麼 | 任一記憶體 bug | 繞過 cage/EPT 約束的特定機制 |

本質取捨：sandbox 用「承認 cage 內失守 + 收束對外通道」換「不必防住每個 bug 也能保住 renderer 進程」。代價是 EPT 的間接存取開銷、以及它**完全不保護 cage 內**——所以一旦找到跨 cage 機制，牆內的任意讀寫就能被接上去。這是一個清醒的、現實的取捨，不是完美防護。

## 踩雷集錦

1. **以為 sandbox 防記憶體 bug**：它**假設**cage 內會被任意讀寫腐敗，完全不防這個。它防的是腐敗**跨出 cage**。拿它當「防 bug」會徹底誤判其價值與逃逸面。
2. **以為 cage 內任意讀寫 = 贏**：在 sandbox 下，cage 內任意讀寫只是**起點**——你還關在 cage 裡，碰不到 cage 外的 C++ 物件/函式指標。要再一步（Part 5）跨出去。
3. **把 pointer compression 當純效能特性**：它在 sandbox 下**兼任安全邊界**（32-bit 指標天然限 cage 內）。理解它的雙重角色才懂牆怎麼成立。
4. **以為 EPT 只是個間接層**：EPT 是對外引用的**唯一受控通道**，帶 index + type tag 檢查。它把「裸指標隨便改」變成「只能改 index、還驗型別」——是牆的關鍵支柱，不是實作細節。
5. **把牆①和牆②混為一談**：本章的 sandbox 是 V8 heap sandbox（牆①，renderer 內、軟體機制）。OS process sandbox（牆②）是另一回事（Ch 1、Ch 39）。逃出牆①你還在 renderer 裡。

## 進階：再往深一層

- **`docs/sandbox.md` 全文**：V8 官方的威脅模型與設計文件，把本章的「假設/目標/不擋」講到最精確。這是 Part 5 所有判斷的最終依據。
- **sandbox 的歷史動機**：V8 團隊公開說明「修 bug 追不上」是 sandbox 的直接動機。理解這個 context 才懂它為何接受「cage 內不設防」。
- **cage 的實際配置**：cage 如何在虛擬位址空間保留 4GB 對齊區間、base 怎麼決定、哪些 space 在 cage 內哪些在外——決定了什麼在牆內什麼在牆外。
- **sandbox 與其他緩解的疊加**：它和 CFI、CheckBounds hardening（Ch 38）各切不同步，疊起來才是縱深。單看一道牆會高估或低估它。

## 本章重點整理

- V8 heap sandbox（牆①）是**心態轉變**的產物：不再假設能防 cage 內腐敗（承認它必然發生），而是設計一道牆讓腐敗**出不了 cage**。
- 兩大支柱：**cage + pointer compression**（32-bit 指標天然限 cage 內，重用效能設計為安全邊界）；**external pointer table**（對外引用走受控、帶 type tag 的查表，而非裸指標）。
- 威脅模型明述：**假設 cage 內已有任意讀寫**，只擋「升級成整個 renderer 的任意讀寫/控制流劫持」，**明確不擋 cage 內腐敗**。
- 因此 Part 5 逃逸面 = 找「繞過 cage/EPT 約束的特定機制」，和 Part 2–4 的「cage 內任意讀寫」是**不同類**的 bug。

## 自我檢核

- [ ] 能用「防爆室」比喻解釋 sandbox 的設計意圖，並說出它假設什麼、擋什麼、不擋什麼。
- [ ] 不看筆記，能說出 sandbox 的兩大支柱，以及 pointer compression 在其中的雙重角色。
- [ ] 能解釋為什麼「cage 內任意讀寫」在 sandbox 下只是起點而非終點。
- [ ] 能說出 Part 5 的逃逸 bug 為什麼和 Part 2–4 的 bug 不同類。

## 延伸閱讀

### 官方 / 設計

- **[The V8 Sandbox（docs/sandbox.md）](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/docs/sandbox.md)**
  - **讀哪裡**：全文，尤其 threat model 與 design 那幾節。
  - **和本章關聯**：本章所有論點的權威第一手；Part 5 的判準。
  - **前提**：Ch 3、Ch 7。

- **[V8 sandbox 的部落格/設計說明（v8.dev 搜 sandbox）](https://v8.dev/blog)**
  - **讀哪裡**：sandbox 動機與進展的說明文。
  - **學到什麼**：為什麼 V8 走向「承認失守、圍堵後果」。
  - **前提**：本章。

### 技術文章

- **[V8 heap sandbox 相關 Project Zero / 研究者分析](https://googleprojectzero.blogspot.com/)**
  - **這篇說什麼**：從攻防雙方看 sandbox 的設計取捨與逃逸思路。
  - **讀哪裡**：涉及威脅模型與 EPT 的段落。
  - **為什麼值得讀**：補齊攻擊方視角，為 Part 5 鋪路。
  - **前提**：本章；Ch 30 會深入 EPT。

懂了牆為什麼這樣蓋、它假設 cage 內已失守，接下來幾章（living in the cage、external pointer table、逃逸技法）進入「在牆內能做什麼、牆的縫在哪」。因安全考量，這幾章以**導讀**形式呈現，帶你定位概念並指向權威公開研究，而非提供可直接運行的逃逸步驟。

→ [Ch 29 living in the cage（導讀）](./29-living-in-the-cage.md)
