# Ch 1 — 瀏覽器利用全貌：攻擊面地圖與本課邊界

> **目標**：先拉高視角，把「瀏覽器利用」這整件事的攻擊面攤成一張地圖——renderer、JS 引擎、GPU、網路、sandbox、broker 各在哪、一條完整 Pwn2Own 鏈長什麼樣，然後明確畫出這門課站在哪一塊、刻意不碰哪一塊。這章沒有 code，是你接下來 40 章的導航圖。

> 這是一章**定位章**，重點是建立地圖與術語，不是底層機制剖析，所以省略「底層機制」維度——那些留給各自的專章。

## 為什麼需要這個？

直接開始拆 type confusion 不是更快嗎？不。因為「瀏覽器利用」是出了名的容易迷路：你會讀到 renderer RCE、sandbox escape、V8 sandbox、site isolation、Mojo、broker、full chain……這些詞彼此疊在一起，而且**同一個字在不同層指不同東西**（「sandbox」在本課至少有兩個完全不同的意思，等下就講）。

沒有一張地圖，你會發生兩種典型迷路：

1. **把不同層的技術混為一談**——以為拿到 V8 的任意讀寫就「進去了」，其實你還被關在 renderer 行程、甚至還被關在 V8 自己的 cage 裡。
2. **不知道一個技術的「上下游」**——讀一篇 writeup 說「我們接著做 sandbox escape」，你分不清他逃的是 V8 的 cage 還是 Chrome 的 process sandbox，於是整篇看不懂。

這章就是把這些層一次排好，讓你之後每學一個技術，都能在地圖上指出「它在這」。

## 先建立直覺：一條完整的瀏覽器鏈

想像攻擊者從「使用者點開一個惡意網頁」到「在對方電腦上以作業系統權限執行程式碼」，要穿過幾道牆：

```
  使用者開啟惡意網頁
        │
        ▼
 ┌──────────────────────────────────────────────┐
 │ renderer 行程（低權限、被 OS sandbox 關住）      │
 │  ┌────────────────────────────────────────┐  │
 │  │ JS 引擎 V8                                │  │
 │  │  ┌──────────────────────────────────┐   │  │
 │  │  │ V8 heap sandbox（cage / ubercage） │   │  │ ← 牆 ①
 │  │  │  JS 物件都住這 4GB cage 裡          │   │  │
 │  │  └──────────────────────────────────┘   │  │
 │  │  bug → 任意讀寫（但還在 cage 內）          │  │
 │  │  突破 cage → renderer 行程記憶體任意讀寫   │  │ ← 牆 ① 被突破
 │  └────────────────────────────────────────┘  │
 │  renderer 內 RCE（可跑 shellcode，但仍是低權限）│
 └──────────────────────────────────────────────┘
        │  透過 Mojo IPC 呼叫更高權限的 broker
        ▼                                            ← 牆 ②（OS process sandbox）
 ┌──────────────────────────────────────────────┐
 │ broker / GPU / network 等較高權限行程           │
 │  第二個 bug → 逃出 OS sandbox                    │
 └──────────────────────────────────────────────┘
        │
        ▼
   以更高權限在 OS 上執行（full chain 完成）
```

兩道牆，兩種「sandbox」，這是最該先分清楚的事：

- **牆 ①：V8 heap sandbox（cage / ubercage）**。這是 V8 **自己**在軟體層畫的界線：就算你在 JS 引擎裡拿到任意讀寫，預設你也只能讀寫那個 4GB cage 裡的東西，碰不到 cage 外的 renderer 記憶體。這是**本課 Part 5 要突破的牆**。
- **牆 ②：OS process sandbox（Chrome 的 renderer sandbox）**。這是作業系統層級的進程隔離（seccomp-bpf、Windows job object、site isolation……），把整個 renderer 行程關在低權限籠子裡。突破它要另一個 bug（通常打 Mojo IPC 或 GPU/broker）。這是 **kernel_pwn / 系統層**的地盤，**本課只在 Ch 39 當 bridge 指路，不深入**。

> 一句話記住：**V8 sandbox（牆①）在 renderer 行程「裡面」，process sandbox（牆②）是 renderer 行程「外面」。** 看任何 writeup，先問「他現在在打哪道牆」。

## 攻擊面地圖：bug 可能長在哪

瀏覽器是巨獸，可被攻擊的面很多。按「第一個 bug」最常落點排：

| 攻擊面 | 典型 bug | 本課涵蓋？ |
|---|---|---|
| **JS 引擎（V8）** | JIT type confusion、OOB、UAF | ✅ **主線，Part 1–5** |
| DOM / Blink | UAF（物件生命週期）、type confusion | ❌（C++ 物件、Oilpan GC，另一套） |
| GPU / ANGLE | 記憶體破壞、command buffer | ❌（Ch 39 提一句） |
| Mojo IPC | 反序列化、權限檢查缺失 | ❌（牆②，Ch 39 指路） |
| 網路 / 協定解析 | parser bug | ❌ |
| WebAssembly | 型別、JIT、記憶體模型 | 🟡（Ch 32 當拿執行的管道，不獨立打） |
| 瀏覽器 UI / 邏輯 | 邏輯漏洞鏈（如 DEVCORE 的 Edge full-chain） | ❌（另一種風格，見本 repo `web_exploitation`） |

為什麼本課押在 **JS 引擎**？三個理由：

1. **它是最大、最肥的 renderer 攻擊面**。幾乎每屆 Pwn2Own 的瀏覽器項目都有人從 JS 引擎（尤其 JIT）進去。
2. **它和你既有的知識接得最漂亮**。你在 `advanced_optimization` 寫過 JIT 最佳化，這裡就是打它的鏡像；利用心法接 `kernel_pwn`。
3. **它的技術最成體系、最可教**。從物件模型到原語到 sandbox 逃逸，有清楚的階梯，適合寫成一本厚書。

> 注意邏輯漏洞鏈這條（表格最後一列）：近年 DEVCORE 用**純邏輯漏洞**（無記憶體破壞）打穿 Edge 拿下 Pwn2Own 高額獎金——那是完全不同的技藝，偏 web/應用層，本 repo 另有 `web_exploitation` 課。本課專注「記憶體破壞 → 原語 → 逃 cage」這條線，兩者互補、不重疊。

## 威脅模型：本課假設攻擊者有什麼、要什麼

把目標與假設寫清楚，後面每個技術才知道「為了什麼而做」：

**起點（攻擊者有的）**：能讓受害者在自己 build 的 / 授權的 d8 或瀏覽器裡跑一段 **攻擊者控制的 JavaScript**。這是瀏覽器的本質——網頁本來就會跑 JS。

**要穿過的（本課範圍）**：
1. 用一個 JS 引擎 bug，拿到**記憶體破壞**（OOB / type confusion / UAF）。
2. 把它工程成**穩定的原語**：`addrof`（洩漏物件位址）、`fakeobj`（偽造物件）、最終**任意讀寫**（AARW）。
3. 突破 **V8 heap sandbox（牆①）**，把「cage 內任意讀寫」升級成「renderer 行程內任意讀寫 + 控制執行流」。

**終點（本課的終點）**：在 renderer 行程內達成可控的 code execution。再往上（牆②，逃 OS sandbox 到更高權限）交棒給 `kernel_pwn`。

> 這個威脅模型有個讓人意外的現代轉折：**V8 直接假設「攻擊者已經拿到任意讀寫」**，然後用 sandbox 去限制「有了任意讀寫又能怎樣」。也就是說，業界已經不指望「完全擋住記憶體破壞」，而是改做「破壞之後的縱深防禦」。這正是 Part 5 整個 Part 的背景，也是為什麼「拿到任意讀寫」在今天只是中場、不是終場。

## 本課的路線圖對應到這張地圖

把 README 的七個 Part 貼到地圖上，你會看到一條清楚的上升線：

```
 Part 1  物件模型與記憶體     → 認識棋盤（值、Map、elements、GC）
 Part 2  漏洞類型             → 找到「怎麼製造記憶體破壞」
 Part 3  JIT：打最佳化        → 最肥的 bug 來源（typer bug → OOB）
 Part 4  原語工程             → 破壞 → addrof/fakeobj/任意讀寫
 Part 5  V8 sandbox 逃逸      → 突破牆①，cage 內 → renderer 內 + 執行
 Part 6  對照/工具/方法學      → JSC/SpiderMonkey、fuzzing、找 n-day、防禦
 Part 7 + Final               → 收束成一條完整 renderer-side exploit
```

每學一章，回來這張圖指一下「我在哪一階」，你就不會迷路。

## 踩雷集錦

1. **把兩種 sandbox 混為一談**：V8 heap sandbox（cage，牆①，renderer 內）≠ Chrome process sandbox（OS 隔離，牆②，renderer 外）。這是本課最重要的一條分辨，看 writeup 必先定位。
2. **以為「任意讀寫＝遊戲結束」**：在現代 V8，任意讀寫只是突破牆①之前的中場；cage 把你關著，還要逃。
3. **把 DOM/Blink 的 UAF 和 V8 的 UAF 當同一回事**：Blink 是 C++ 物件、Oilpan GC，攻擊手法另一套；本課的 UAF（Ch 11）指 V8 JS heap。
4. **以為 Pwn2Own 的「瀏覽器」只靠一個 bug**：完整鏈通常至少兩個 bug（renderer RCE + sandbox escape），有時更多。本課只負責前半。
5. **把邏輯漏洞鏈和記憶體破壞鏈混談**：DEVCORE 式的純邏輯 full-chain 和本課的記憶體破壞路線是兩種技藝，別套用彼此的直覺。

## 進階：再往深一層

- **Site Isolation**：Chrome 讓不同網站跑在不同 renderer 行程，大幅限制「一個 renderer RCE 能偷到什麼」。它抬高了牆②的價值——這也是為什麼現代鏈幾乎必含 sandbox escape。想了解可讀 Chromium 的 Site Isolation 設計文件。
- **V8 sandbox 的定位演進**：V8 sandbox 從實驗性走到預設開啟，背後是「記憶體安全擋不住、改做縱深」的策略轉向。Ch 28 會深講，這裡先知道它是「刻意不擋 bug、只限制 bug 後果」的設計。
- **各家引擎的攻擊面差異**：Safari 的 JavaScriptCore、Firefox 的 SpiderMonkey 攻擊面與 V8 不同（Part 6 的 Ch 34/35 對照）。Pwn2Own 的 Safari/Firefox 項目常是 saelo、STAR Labs 等的主場。
- **延伸到完整鏈**：想看一條真實 full chain 長什麼樣，Ch 39 會給 bridge 與路標；真正的 OS sandbox escape 深度在 `kernel_pwn`。

## 本章重點整理

- 一條完整瀏覽器鏈要穿過兩道牆：**V8 heap sandbox（牆①，renderer 內，本課 Part 5 打）** 與 **OS process sandbox（牆②，renderer 外，交棒 kernel_pwn）**。
- 本課押在 **JS 引擎（V8）** 這個最大的 renderer 攻擊面，終點是 renderer 內可控執行。
- 現代威脅模型假設「攻擊者已有任意讀寫」，所以 sandbox 逃逸是重頭戲，任意讀寫只是中場。
- 看任何 writeup，先在這張地圖上定位「他在打哪道牆、哪個攻擊面」。

## 自我檢核

- [ ] 不看筆記，能畫出那兩道牆，並說出各在 renderer 行程的裡面還是外面、本課負責哪一道。
- [ ] 有人說「我拿到 V8 任意讀寫了」，你能說出他還被關在哪、下一步要幹嘛。
- [ ] 能說出本課為什麼選 JS 引擎而不是 DOM 或 Mojo 當主線。
- [ ] 能分辨「記憶體破壞鏈」和「邏輯漏洞鏈」是兩種不同技藝。

## 延伸閱讀

### 技術文章 / 研究

- **[The Last Proof of Human Craft: Forging a Microsoft Edge Full Chain with Logic Bugs Only](https://devco.re/blog/2026/10/28/the-last-proof-of-human-craft-forging-a-microsoft-edge-full-chain-with-logic-bugs-only-en/)** — Orange Tsai / DEVCORE
  - **這篇說什麼**：一條**不靠記憶體破壞**的 Edge full chain，純邏輯漏洞串成。
  - **讀哪裡**：整體鏈的結構（哪幾道牆、各用什麼）；技術細節當見識。
  - **為什麼值得讀**：讓你親眼看到「另一種」瀏覽器攻擊範式，確立本課記憶體破壞路線的邊界。
  - **前提**：本章地圖讀完即可。

- **[An Introduction to Chrome Exploitation — Maglev Edition](https://www.matteomalvica.com/blog/2024/06/05/intro-v8-exploitation-maglev/)** — Matteo Malvica
  - **這篇說什麼**：從零到一個 V8 renderer 利用的完整走讀，正好對應本課 Part 1–5 的路線。
  - **讀哪裡**：開頭的攻擊面與路線鋪陳；細節隨課程進度回來對照。
  - **為什麼值得讀**：它的路線和本課幾乎同構，可當平行讀物。

### 官方 / 設計文件

- **[Chromium — Site Isolation](https://www.chromium.org/Home/chromium-security/site-isolation/)**
  - **讀哪裡**：概念與威脅模型那節。
  - **學到什麼**：牆②為什麼存在、它限制了 renderer RCE 能偷到什麼——本章「為何現代鏈必含 sandbox escape」的依據。
  - **前提**：知道「行程隔離」大概是什麼。

### 持續追蹤

- **[Pwn2Own 結果與各隊 writeup（ZDI / 各團隊 blog）](https://www.zerodayinitiative.com/blog)**
  - **讀哪裡**：每屆瀏覽器項目的總結；再順藤摸瓜到 DEVCORE、STAR Labs、Theori 的對應長文。
  - **為什麼值得讀**：最快掌握「現在真實世界從哪裡進、穿幾道牆」，校準本課在真實研究中的位置。

地圖有了，術語對齊了。從下一章起正式進棋盤——先把 V8 怎麼表示一個「值」弄清楚，這是所有讀記憶體、算 offset 的地基。

→ [Ch 2 V8 四層執行引擎與 GC 總覽](./02-v8-execution-tiers.md)
