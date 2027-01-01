# Ch 38 — 緩解與防禦

> **目標**：從防禦方的視角把全課串起來——V8 與 Chrome 用了哪些緩解（mitigation）來**提高利用成本、限制利用後果**：CheckBounds hardening、V8 heap sandbox、CFI、pointer compression cage、Site Isolation、以及控制流與記憶體的硬化。理解每個緩解「擋的是哪一步、擋不住什麼」，才知道攻防雙方現在站在哪、下一步往哪走。

> **環境**：概念與防禦分析章。各緩解的開關/預設/覆蓋面版本敏感，本章講設計意圖與攻防定位，具體以你分析的 build 為準。

## 為什麼需要這個？

這門課一路在講「怎麼理解一個 bug 怎麼被利用」。但現代瀏覽器不是赤裸的——它疊了一層又一層緩解，每一層都針對利用鏈的某一步。如果你只懂「乾淨環境下的利用」，面對真實 Chrome 會處處碰壁而不知為何。反過來，防禦方要知道**每個緩解實際擋住了什麼、沒擋住什麼、成本多少**，才能做對投資。

緩解的設計哲學值得單獨理解：成熟的緩解**不試圖消滅 bug**（bug 消不完），而是**切斷 bug 到危害之間的某一步**，或**提高某一步的成本/不確定性**。V8 heap sandbox 的設計假設甚至明說「假設 renderer 內會有記憶體腐敗」——它的目標不是防腐敗，是讓腐敗**出不了 renderer**。看懂這種「假設會失守、防止失守擴散」的縱深防禦思路，是這門課給防禦方最重要的一課。

## 先建立直覺

把一條完整利用鏈想成一排骨牌，緩解是插在骨牌之間的擋板：

```
  bug → 初始原語 → 任意讀寫 → 繞過 ASLR → 控制流劫持 → sandbox 逃逸 → OS
   │        │           │           │            │             │
   │     CheckBounds  V8 heap     （洩漏難度）  CFI/        OS process
   │     hardening    sandbox                   控制流硬化   sandbox + Site Isolation
   │
  fuzzing 在發布前先攔掉一部分
```

一句話直覺：**沒有一個緩解能擋住整條鏈；每個只插在某兩塊骨牌之間，讓那一步更貴或更不確定。防禦是縱深的——攻擊方要連過好幾道，任何一道沒繞過就斷鏈。**

## 緩解逐個看：擋哪一步

**(1) Fuzzing（發布前）**：不是執行期緩解，是**上游減少 bug**。廠商跑 Fuzzilli（Ch 36）等在發布前找並修掉 bug。擋的是「bug 存在」本身的一部分。擋不住：沒被 fuzzer 撞到的深層 bug、邏輯 bug。

**(2) CheckBounds hardening（Ch 18）**：在 JIT 的記憶體存取底層加一道無法被 typer 繞過的夾制/trap。擋的是「typer bug → 任意 OOB」這一步——讓純 typer bug 多半只能 crash。擋不住：影響 length 本身的 bug、非 typer 的 OOB、UAF。成本：極低（一道夾制指令）。

**(3) V8 heap sandbox / pointer compression cage（Ch 3、Ch 28–30）**：把 V8 heap 的腐敗後果**限制在 4GB cage 內**，cage 外的指標（backing store 等）改走 external pointer table 間接存取。擋的是「cage 內任意讀寫 → cage 外、整個 renderer 位址空間」這一步。擋不住：cage 內的為所欲為（它不防這個）、EPT 本身的 bug。設計假設明說「cage 內會有腐敗」。

**(4) CFI（Control-Flow Integrity，Ch 31 相關）**：限制間接呼叫/跳轉只能到合法目標，讓「拿到任意寫 → 劫持控制流到任意位址」變難。Chrome 用 Windows CET（shadow stack）、以及編譯器層的 CFI。擋的是控制流劫持這一步。擋不住：data-only 攻擊（不劫持控制流，只改資料，如本 repo kernel_pwn 課講的）、JIT 噴射繞過。

**(5) JIT 相關硬化**：W^X（可寫不可執行、可執行不可寫，防直接寫 JIT code）、JIT code 的常數致盲（constant blinding，防把 shellcode 藏進 JIT 常數）、以及限制 WASM/JIT 頁的可控性。擋的是「把 shellcode 弄進可執行頁」這一步。

**(6) Site Isolation + OS process sandbox（牆②，Ch 1、Ch 39）**：每個 site 一個 renderer process，renderer 被 OS 層沙箱（seccomp-bpf / Windows AppContainer 等）關住。擋的是「renderer 內全權 → 碰其他 site 資料 / 碰 OS」這一步——這是本課範圍的終點、kernel_pwn 的起點。

## 底層機制：縱深防禦為什麼有效

把緩解疊起來的威力不是加法，是**乘法**——攻擊方要**連續**繞過多道，任何一道失敗就斷鏈：

```
  P(完整利用成功) ≈ P(有 bug) × P(繞過 hardening) × P(繞過 sandbox)
                     × P(繞過 CFI) × P(逃出 OS sandbox)
  每項 < 1，連乘急遽變小 → 完整鏈（尤其 renderer→OS 的全鏈）變得昂貴、脆弱
```

這就是為什麼現代瀏覽器全鏈利用**動輒要串好幾個 bug**（一個拿 renderer RCE、一個逃 sandbox、可能還要一個提權）——每道牆要一把對應的鑰匙。對攻擊方，這抬高了成本與被偵測風險；對防禦方，這意味著「補強任何一道牆都有乘法價值」，以及「最弱的那道牆決定整體強度」。

### 緩解的共同設計原則

```
  假設失守：假設上一層會被攻破（「renderer 會有記憶體腐敗」），設計下一層去圍堵。
  切斷而非消滅：不防 bug，防 bug→危害的某一步。
  成本不對稱：緩解對防禦方成本低（一道夾制、一次 process 切分），
             對攻擊方成本高（要研究繞法、串更多 bug）。
  可及性優先：預設開、全面覆蓋，而非靠使用者設定。
```

## 對比與取捨

| 緩解 | 擋利用鏈哪一步 | 擋不住什麼 | 防禦方成本 |
|---|---|---|---|
| Fuzzing（發布前） | bug 存在 | 沒撞到的、邏輯 bug | 算力 + 分診人力 |
| CheckBounds hardening | typer bug → 任意 OOB | length 類、UAF、非 typer OOB | 極低 |
| heap sandbox / cage | cage 內 → 整 renderer | cage 內腐敗、EPT bug | 中（EPT 間接開銷） |
| CFI / 控制流硬化 | 控制流劫持 | data-only 攻擊 | 低—中 |
| JIT 硬化（W^X 等） | shellcode 進可執行頁 | ROP/JOP、資料攻擊 | 低 |
| Site Isolation + OS sandbox | renderer → 其他 site / OS | sandbox 逃逸 bug（kernel 等） | 高（記憶體/process） |

本質取捨：每道緩解都是「以可接受的效能/複雜度成本，換掉攻擊鏈的某一步」。沒有銀彈，但**縱深疊加**讓整體成本對攻擊方呈乘法上升。防禦投資的智慧在於補強最弱、覆蓋面最廣、成本最低的那幾道。

## 踩雷集錦

1. **以為某個緩解「擋住了利用」**：沒有單一緩解擋住整條鏈。每個只切一步。評估防禦要問「它切哪一步、哪些步還通」。
2. **以為 heap sandbox 防記憶體腐敗**：相反——它**假設**cage 內會腐敗，目標是圍堵不外洩。拿它當「防 bug」會誤判它的價值與限制。
3. **把 CFI 當萬能**：CFI 擋控制流劫持，但擋不住 **data-only 攻擊**（只改資料不改控制流）。越是硬化控制流，攻擊越往 data-only 走——這是攻防演化的現況。
4. **忽略「crash ≠ 安全」的反面**：hardening 把很多 bug 降成 crash（可利用性沒了），但 crash 本身是 DoS，且 crash 可能洩漏資訊或被串接。降級不等於無害。
5. **以為緩解只對攻擊方有意義**：防禦方讀這章是為了**投資決策**——哪道牆最弱、補強哪裡 CP 值最高、新功能（如 Maglev、WASM 新特性）有沒有同步加上既有緩解（Ch 21 的跨層不一致）。

## 進階：再往深一層

- **V8 sandbox 的威脅模型文件**：讀 `docs/sandbox.md`，理解它明確的假設（「cage 內腐敗不可避免」）與不保證什麼。這是「假設失守」設計哲學最清楚的範本（Ch 28 深入）。
- **MiraclePtr / *Scan（Chrome 的 UAF 緩解）**：Chrome 對 C++ 層 UAF 的緩解（如 BackupRefPtr）。雖然主要針對 Blink/瀏覽器進程而非 V8 JS heap，但理解它補齊「瀏覽器整體記憶體安全」的圖。
- **記憶體安全語言的長線**：Chrome/Mozilla 把部分元件改寫為 Rust 的趨勢，是「從根本減少記憶體 bug」的上游防禦。和執行期緩解互補。
- **偵測而非只防堵**：除了擋，還有偵測（崩潰遙測、異常行為偵測）。本 repo kernel_pwn 的 defense-detection 章有對應思路，可橫向對照。

## 本章重點整理

- 現代瀏覽器用**縱深緩解**：每道只切利用鏈的某一步（hardening 切 typer→OOB、sandbox 切 cage→renderer、CFI 切控制流劫持、OS sandbox 切 renderer→OS）。
- 設計哲學是**假設失守、切斷而非消滅、成本不對稱、預設全覆蓋**——heap sandbox 甚至明說假設 cage 內會腐敗。
- 威力來自**乘法**：攻擊方要連過多道，任一道沒繞就斷鏈，這是全鏈利用昂貴的根本原因。
- 每個緩解都有擋不住的面（hardening 擋不住 length 類/UAF、CFI 擋不住 data-only）——攻防沿著這些縫隙持續演化。

## 自我檢核

- [ ] 能把一條完整利用鏈畫出來，並在每兩步之間標出對應的緩解。
- [ ] 不看筆記，能說出三個緩解各切哪一步、各擋不住什麼。
- [ ] 能解釋「縱深防禦為什麼是乘法效果」，以及它對防禦投資的意涵。
- [ ] 能說明 heap sandbox 的設計假設，以及為什麼「它不防記憶體腐敗」不是缺陷而是設計。
- [ ] 能舉例說明「緩解把 bug 降級成 crash」為什麼不等於完全無害。

## 延伸閱讀

### 官方 / 設計文件

- **[The V8 Sandbox（docs/sandbox.md）](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/docs/sandbox.md)**
  - **讀哪裡**：威脅模型與設計假設那幾節。
  - **和本章關聯**：「假設失守、圍堵後果」哲學最清楚的第一手。
  - **前提**：Ch 3；Ch 28 會深入。

- **[Chrome Security: Memory safety / Site Isolation](https://www.chromium.org/Home/chromium-security/memory-safety/)**
  - **讀哪裡**：memory safety 策略總覽、Site Isolation 動機。
  - **學到什麼**：Chrome 整體防禦藍圖，把本課放進更大的安全架構。
  - **前提**：本章 + Ch 1。

### 技術文章

- **[Circumventing Chrome's hardening of typer bugs](https://doar-e.github.io/blog/2019/05/09/circumventing-chromes-hardening-of-typer-bugs/)** — Jeremy Fetiveau
  - **這篇說什麼**：具體示範一個緩解（CheckBounds hardening）如何被繞過——攻防演化的鮮活案例。
  - **讀哪裡**：hardening 機制與繞法。
  - **為什麼值得讀**：讓「緩解擋一步、攻擊找縫」不只是口號，而是看得見的你來我往。
  - **前提**：本章 + Ch 18。

- **[V8 heap sandbox 相關 Project Zero / 設計討論](https://googleprojectzero.blogspot.com/)**
  - **這篇說什麼**：sandbox 的攻防與其設計取捨的討論。
  - **讀哪裡**：涉及 sandbox 威脅模型與繞過思路的段落。
  - **為什麼值得讀**：補齊防禦方與攻擊方對同一道牆的不同視角。
  - **前提**：本章 + Ch 28。

防禦的全圖有了。最後兩章收束整門課：一章把 renderer 內的終點**銜接**到 OS process sandbox 與 kernel_pwn（牆②），一章給你持續精進的研究流程與資源地圖。

→ [Ch 39 銜接：從 renderer sandbox 到 OS](./39-bridge-renderer-sandbox-os.md)
