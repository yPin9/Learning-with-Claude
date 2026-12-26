# Ch 29 — 案例：Joplin 與 Trix 編輯器的 mXSS（post-mortem）

> **目標**：用兩個公開、已修補的真實案例，把前三章的機制落到地面：Joplin（CVE-2025-24028，淨化器與瀏覽器對「註解」解析不一致）與 Trix 富文字編輯器（CVE-2024-53847，貼上內容觸發的 mXSS）。每個案例講清楚**根因**（哪兩套解析規則分歧）、**修補版本**、**怎麼偵測**、**怎麼修**。以機制與防禦為主，不給可運作攻擊；動手類比只在自架／本機 parser 上跑。

> **環境**：Node.js v22.4.1 + `parse5` + `htmlparser2`（用來把「淨化器底層 tokenizer」和「瀏覽器真相」對照）。實測於 Windows ACP 950 主機。

> **認識論誠實（請先讀）**：本章的案例事實以公開 advisory／CVE 為準，作者**未自行重現 Joplin／Trix 本體**（沒有架起對應版本的應用），故案例本身標為「依公開資料，未自行重現」。但兩者的**根因機制**（註解邊界分歧、往返變異）作者在本機用 `parse5`／`htmlparser2` 做了**機制類比實測**並貼真實輸出。另外，本章原規劃題為「Joplin 與 Xmind」，但查證公開資料後，與該編輯器家族對應、可查證的 mXSS 公開案例是 **Trix**（被 Basecamp 等大量產品採用的富文字編輯器）；作者無法證實 Xmind 使用 Trix，故據實改寫為「Joplin 與 Trix」。版本與編號以下引用的來源為準。

## 為什麼需要這個？

[Ch 26](./26-html-tolerant-parsing.md)–[Ch 28](./28-mutation-xss.md) 把 mXSS 的機制講透了：容錯解析的改寫點、兩套世界觀、不動點失敗。但機制看久了容易覺得「這是理論上的邊角」。這一章要用兩個**真的發生過、真的被修補過**的案例，證明這些機制會在成熟、廣泛使用的軟體裡造成真實漏洞——而且它們的根因，恰好分別對應前面講過的兩個改寫點：**註解邊界**（Joplin）與**往返變異／貼上管線**（Trix）。

post-mortem 的價值不在「看別人中招」，在於把「根因 → 修補 → 偵測 → 修法」這條鏈完整走一遍，讓你面對自家系統時能照著做同樣的分析。每個案例我們都收在「你怎麼在自己的系統裡偵測同類問題、怎麼修」。

## 案例一：Joplin —— 註解解析的分歧（CVE-2025-24028）

### 事實卡（依公開 advisory）

| 項目 | 內容 | 來源 |
|---|---|---|
| 編號 | CVE-2025-24028 / GHSA-5w3c-wph9-hq92 | GitHub Security Advisory |
| 受影響 | joplin-desktop 3.2.6 – 3.2.11（3.1.24 尚無此問題） | GHSA |
| 修補版本 | 3.2.12 | OSV / 發行紀錄 |
| 引入 commit | 9b50539（advisory 標示） | GHSA |
| 回報者 | personalizedrefrigerator | GHSA |
| 公告日 | 2025-02-07；CVSS 3.1 = 7.8（High） | GHSA |
| 根因（advisory 原話） | 「Joplin 的 HTML 淨化器處理註解的方式，和瀏覽器處理註解的方式不同」 | GHSA |

> 影響面補充（advisory）：觸發點在使用者把一則惡意筆記**切換到 Rich Text Editor** 時；Markdown viewer 也受影響，但它是 cross-origin isolated，限制了 JavaScript 觸及 Joplin 頂層 `window` 的能力。advisory 的 PoC 把註解和 `<math>`、`<style>`、帶 `onerror` 的 `<img>` 混在一起——正是 [Ch 26](./26-html-tolerant-parsing.md)/[Ch 28](./28-mutation-xss.md) 的命名空間 + raw-text + 註解疊加。

### 根因：哪兩套解析規則分歧

advisory 把根因明確歸到一句話：**淨化器對「註解到哪裡開始、到哪裡結束」的規則，和瀏覽器的 HTML 註解規則不同。** 這正是 [Ch 26](./26-html-tolerant-parsing.md) 改寫點六（註解與偽註解）的真實後果。

Joplin 的 HTML 淨化建立在 `sanitize-html` 之上，其底層 tokenizer 是 `htmlparser2`（此一技術棧為社群文件與二手來源所述；**GHSA 原文未點名 library**，故把 library 細節當待查）。問題的形狀是：**當 tokenizer 對「這段是不是註解、註解在哪裡閉合」的判斷，和瀏覽器的 HTML5 偽註解規則對不齊時**，淨化器可能把一段其實是「活元素」的內容當成「惰性註解內容」而放行，瀏覽器重解析時卻把它當活元素建出來——`<img onerror>` 就此復活。

我們無法在此重現 Joplin 本體，但可以用 `parse5`（瀏覽器真相）對照「一個以 `htmlparser2` 為視角的淨化器」，把**同一類註解邊界分歧**跑出來。最乾淨的是「abrupt closing（提前閉合）」：

```javascript
// ch29_comment.mjs（節錄）— 機制類比，非 Joplin 原始 payload
import { parseFragment, serialize } from 'parse5';
import { Parser } from 'htmlparser2';

function sanitizerView(html){          // 淨化器底層 tokenizer 怎麼切
  const out=[];
  const p=new Parser({
    oncomment(d){ out.push('[COMMENT 惰性]'+JSON.stringify(d)); },
    onopentag(n,a){ out.push('[ELEMENT '+n+' '+JSON.stringify(a)+']'); },
    ontext(t){ if(t.trim()) out.push('[TEXT]'+JSON.stringify(t)); },
  });
  p.write(html); p.end();
  return out.join(' ');
}
const rt = (h) => serialize(parseFragment(h));   // 瀏覽器真相

const v = '<!-->x<img src=a onerror=b>';
console.log('向量        : ' + v);
console.log('淨化器視角  : ' + sanitizerView(v));
console.log('瀏覽器樹    : ' + rt(v));
```

真實輸出：

```text
向量        : <!-->x<img src=a onerror=b>
淨化器視角  : [COMMENT 惰性]"" [TEXT]"x" [ELEMENT img {"src":"a","onerror":"b"}]
瀏覽器樹    : <!---->x<img src="a" onerror="b">
```

讀這個輸出：`<!-->` 在 HTML5 規格裡是一個**立刻閉合的空註解**（abrupt-closing comment，`<!-->` 等同 `<!---->`），不是「一段從 `<!--` 延伸到後面某個 `-->` 的大註解開頭」。所以後面的 `x<img onerror=b>` 是**註解外的活內容**——兩個 parser 在這裡其實一致，都建出活的 `img`。

問題出在哪？出在一個**心智模型錯誤的淨化器作者**身上：若有人直覺地以為「`<!--` 到下一個 `-->` 之間全是註解」，他會把 `<!-->x<img src=a onerror=b>-->` 這種輸入裡的 `<img>` 當成「包在註解裡、無害」而整段保留或放行，但瀏覽器在 `<!-->` 就把註解關掉了，`<img onerror>` 是活的。**「註解從哪裡閉合」這條規則，淨化器和瀏覽器只要有一個字的落差，就釋放出一個活元素。** Joplin 的 bug 就是這條規則在它的淨化器與瀏覽器之間對不齊的某個具體形式。

把這個「心智模型錯誤」直接寫成程式碼，分歧就赤裸地現形。下面的 `naiveStripComments` 就是「`<!--` 到下一個 `-->` 之間整段當註解刪掉」這個直覺的最短實作：

```javascript
// ch29_naive.mjs — 機制類比，非 Joplin 原始碼
import { parseFragment, serialize } from 'parse5';
const rt = (h) => serialize(parseFragment(h));
const naiveStripComments = (h) => h.replace(/<!--[\s\S]*?-->/g, '');   // 直覺型註解剝除

for (const v of ['<!-->x<img src=a onerror=b>-->',
                 '<!-- a --><img src=x onerror=y><!-- b -->']){
  console.log('向量         : ' + v);
  console.log('  直覺剝除後 : ' + JSON.stringify(naiveStripComments(v)));
  console.log('  瀏覽器樹   : ' + rt(v));
  console.log('');
}
```

真實輸出：

```text
向量         : <!-->x<img src=a onerror=b>-->
  直覺剝除後 : ""
  瀏覽器樹   : <!---->x<img src="a" onerror="b">--&gt;

向量         : <!-- a --><img src=x onerror=y><!-- b -->
  直覺剝除後 : "<img src=x onerror=y>"
  瀏覽器樹   : <!-- a --><img src="x" onerror="y"><!-- b -->
```

第一行就是 Joplin 類 bug 的骨架：直覺剝除器的正則從開頭的 `<!--` 貪婪地吃到**最後**那個 `-->`，於是把整串字當成一個大註解刪光，淨化輸出是空字串——它深信「這裡什麼活內容都沒有」。但瀏覽器在 `<!-->`（abrupt-closing）就把註解關掉，`x<img onerror=b>` 是註解外的活內容，末尾的 `-->` 掉成文字 `--&gt;`。**淨化器看到空、瀏覽器看到一個帶 `onerror` 的活 `img`——這就是「淨化說乾淨、瀏覽器建出危險樹」在註解邊界上的最小現場。**

一個誠實的補充：若把上面的 `naiveStripComments` 換成**真正的 tokenizer**（如 `htmlparser2`），對同一組向量跑，它對「註解到哪裡閉合」的判斷其實和 `parse5` 大致對齊——因為它實作的是接近 HTML5 的 tokenization。這反過來說明 Joplin 類風險的真正來源：**不是「用了哪個 library」，而是「註解邊界規則是不是手寫／簡化的」。** GHSA 原文沒點名 library（本章也據此把技術棧標為待查），但無論底層是什麼，只要有一段邏輯用「自己一套」判斷註解邊界，這條縫就在。

### 怎麼偵測

- **對你的淨化器跑「註解邊界向量集」的差分**：用本章的手法，把一組註解變體（`<!-->`、`<!--!>`、`<! >`、`<?php ?>`、`<//`、`</ >` 等偽註解形式）各自「淨化 → 丟回 `parse5` 重解析」，比對淨化器認定的結構和瀏覽器建出的樹。只要有一個向量讓「淨化器當惰性註解、瀏覽器建出活元素」，就是 Joplin 類的洞。這就是 [Ch 27](./27-sanitizer-vs-browser.md) 的 `assertSafe` 加上一組專打註解的向量。
- **版本偵測**：若你的產品依賴 Joplin 或 `@joplin/renderer`，用 SCA（software composition analysis）比對版本是否 < 3.2.12。
- **CI 迴歸**：把註解向量集固定進 CI，每次升級淨化器或改設定都重跑（[練習 E](./practice-e-mxss-differ-harness.md)）。

### 怎麼修

- **升級**：Joplin → 3.2.12 以上。這是最直接的修法（上游已把註解處理對齊）。
- **根因層修法**：不要讓淨化走「自己一套註解規則」。要嘛用和瀏覽器同一套解析引擎（DOM 層、[Ch 27](./27-sanitizer-vs-browser.md)）、要嘛乾脆**完全移除註解節點**（很多淨化器預設就剝掉所有 comment——這把「註解邊界分歧」整類問題一刀切掉，是最省事的縱深）。
- **架構層修法**：切斷二次解析（[Ch 28](./28-mutation-xss.md)）——Joplin 的觸發點是「切換到 Rich Text Editor 時重新解析」，這正是一次 `序列化 → 重解析` 的往返。能減少這種往返，就少一個變異窗口。

「完全移除註解節點」為什麼是最省事的縱深，用 DOMPurify 預設行為一句話驗證：

```javascript
import createDOMPurify from 'dompurify';
import { JSDOM } from 'jsdom';
const DP = createDOMPurify(new JSDOM('').window);
console.log(JSON.stringify(DP.sanitize('a<!-- <img src=x onerror=y> -->b')));
```

真實輸出（DOMPurify 3.5.2）：`"ab"`。註解節點（連同裡面不管寫了什麼）被整個剝掉——輸出裡**沒有任何註解**，於是「註解邊界對不齊」這整類問題在它身上根本無從發生。這就是「移除整類危險節點」比「把邊界判斷做得更準」更省事的縱深：你不是去贏那場「註解到哪裡閉合」的競賽，而是讓那場競賽不存在。Joplin 類淨化器若保留註解，就自願參加了這場它多半會輸的競賽。

## 案例二：Trix 編輯器 —— 貼上觸發的 mXSS（CVE-2024-53847）

### 事實卡（依公開 advisory）

| 項目 | 內容 | 來源 |
|---|---|---|
| 編號 | CVE-2024-53847 / GHSA-6vx4-v2jw-qwqh | GitHub Security Advisory |
| 受影響 | trix ≥1.0.0 <1.3.3，且 ≥2.0.0 <2.1.9 | GitLab advisory DB |
| 修補版本 | 1.3.3 與 2.1.9 | advisory |
| 回報者 | HackerOne 研究者 sudi | 二手來源（搜尋結果） |
| 嚴重度 | CVSS 3.1 = 5.4（Medium），需使用者互動 | advisory |
| 根因（advisory 原話） | 「Trix 在貼上惡意內容時存在 XSS + mutation XSS」 | advisory |
| 修法 | 對貼上內容改用 DOMPurify 處理 | 二手來源 |

### 根因：貼上管線是一條隱藏的「序列化 → 重解析」

Trix 是一個 contenteditable 富文字編輯器。它的 mXSS 根因不在「某個字元的解析分歧」，而在 [Ch 28](./28-mutation-xss.md) 講的**往返管線**：使用者貼上（paste）一段 HTML 時，瀏覽器的剪貼簿把內容交給編輯器，編輯器對它做處理（正規化、轉成自己的文件模型、再塞回 DOM）。這整條路徑裡藏了不只一次「把內容序列化成字串、再在新 context 下重新解析」。

貼上管線特別毒，因為：

```text
   來源頁面的 DOM（已渲染）
        │ 複製 → 剪貼簿（序列化成 HTML 字串，命名空間/上下文可能遺失）
        ▼
   目標編輯器 paste 事件
        │ 編輯器讀 clipboardData 的 HTML
        │ 做自己的清理/正規化（在它的世界觀下）
        ▼ 塞回 contenteditable（瀏覽器再解析一次）
   最終 DOM ── 可能和編輯器清理時審查的樹不同 → mXSS
```

這條路徑是 Michał Bentkowski "copy & paste" mXSS 研究的主戰場：複製時的序列化 + 貼上時的重解析，正是不動點失敗最自然的觸發環境。Trix 的 bug 是它在這條管線上的清理不足以涵蓋瀏覽器重解析後的結果。

值得數一下這條管線上到底有幾次 HTML 解析：(1) 來源頁面本來就是解析過的 DOM；(2) 複製時瀏覽器把選取範圍**序列化**成 clipboard 的 HTML flavor；(3) 編輯器讀到字串、做正規化時可能再解析一次；(4) 塞回 `contenteditable` 時瀏覽器**再解析**。四個環節裡至少有兩次「序列化 → 重解析」的完整往返，每一次都是 [Ch 28](./28-mutation-xss.md) 的變異窗口。一個只在「自己正規化那一步」做安全判定的編輯器，判的是第 3 步的樹，使用者看到的是第 4 步的樹——中間隔著一次它沒審查的重解析。這就是為什麼貼上管線的風險不是「多一個輸入欄位」，而是「多好幾次解析邊界」。

### 修補為什麼是「改用 DOMPurify」

advisory 的修法（二手來源）是：**對貼上內容改用 DOMPurify 淨化**。這印證了 [Ch 27](./27-sanitizer-vs-browser.md) 的結論——自己手寫的清理（世界觀和瀏覽器不一致）換成成熟的 DOM 層淨化器（世界觀和瀏覽器幾乎重合），把分歧縫收窄到最小。這不是「DOMPurify 是銀彈」，而是「在 paste 這種必然有往返的管線上，你需要一個世界觀貼近瀏覽器、且會淨化到穩定的淨化器」。

### 怎麼偵測

- **針對貼上/匯入管線做差分**：任何「接受外部 HTML → 自己處理 → 塞回 DOM」的路徑都要當成 Trix 類風險點。把它的「處理後輸出」丟回 `parse5` 重解析、檢查是否冒出可執行節點（[Ch 28](./28-mutation-xss.md) 的 `assertSafe`）。
- **盤點所有 `innerHTML`／`contenteditable`／富文字編輯器**：這些是 mXSS 往返最常見的宿主。對每一個問：「外部內容進來後，被解析了幾次？每次在什麼 context？」
- **版本偵測**：依賴 Trix 的產品比對版本（<1.3.3 或 2.0.0–2.1.8）。注意 Trix 後續還有多個 XSS 修補（2.1.16、2.1.17、2.1.20…），SCA 要追到最新。

### 怎麼修

- **升級 Trix** 到 1.3.3 / 2.1.9 以上（並持續追後續修補）。
- **貼上管線一律過成熟 DOM 層淨化器**：這是 Trix 官方採取的修法，也是通則。
- **減少往返次數**：編輯器若能在 DOM 節點層面搬運內容（而非「序列化成字串再 `innerHTML`」），就少一次重解析（[Ch 28](./28-mutation-xss.md) 的「切斷二次解析」）。

## 兩案對照：同一個骨架，兩個改寫點

| | Joplin | Trix |
|---|---|---|
| 分歧落在哪個改寫點 | 註解邊界（[Ch 26](./26-html-tolerant-parsing.md) 改寫點六） | 往返變異 / 貼上管線（[Ch 28](./28-mutation-xss.md)） |
| 兩套規則是誰 vs 誰 | 淨化器（htmlparser2 類）註解規則 vs 瀏覽器 HTML5 偽註解規則 | 編輯器清理世界觀 vs 瀏覽器重解析 |
| 觸發動作 | 切換到 Rich Text Editor（一次重解析） | 貼上（複製序列化 + 貼上重解析） |
| 修補版本 | 3.2.12 | 1.3.3 / 2.1.9 |
| 共同的修法 | 對齊世界觀 / 剝註解 / 減少往返 | 改用成熟淨化器 / 減少往返 |

兩個案例表面完全不同（一個筆記軟體、一個編輯器元件；一個栽在註解、一個栽在貼上），但骨架是同一個——這正是本課 [Ch 1](./01-confusion-overview.md) 的主軸：**同一份內容，兩個元件（淨化器與瀏覽器）理解不一致。** 修法也收斂到同一組原則：讓做安全判定的解析器和做最終渲染的解析器用同一套世界觀，並盡量減少內容跨越解析邊界的次數。

## 把這套 post-mortem 方法套到你自己的系統

兩個案例真正的用處，是提供一套可複製的分析動作。面對你自己系統裡任何「接受外部 HTML 並顯示」的功能（留言、筆記、富文字、匯入、預覽），照以下順序走一遍：

1. **畫出內容的解析次數與 context。** 從「外部 HTML 進入」到「最終渲染」，中間經過幾次 HTML 解析？每次在什麼父元素 context 下？每多一次解析，就多一個 [Ch 28](./28-mutation-xss.md) 的往返變異窗口。Joplin 栽在「切換到 Rich Text Editor」那次重解析、Trix 栽在「貼上」那次——這兩個都是在資料流圖上才看得出來的「隱藏的第二次解析」。

2. **定位做安全判定的那個解析器，和做最終渲染的那個解析器。** 它們是同一個嗎？用同一套規則嗎？Joplin 的淨化器（htmlparser2 類）和瀏覽器對註解的規則不同——**判定和渲染用了兩套世界觀**，這就是 [Ch 27](./27-sanitizer-vs-browser.md) 的核心風險在真實系統裡的樣子。

3. **對那個落差跑差分。** 把「判定器認為安全的輸出」丟給「渲染器用的 parser（`parse5`）」重解析，比對。這就是 Joplin 類（註解邊界向量）與 Trix 類（往返向量）各自的偵測手法。

4. **收斂到修補層級。** 能對齊世界觀（用同一套 parser）就對齊；不能就剝掉整類危險節點（如所有 comment）；最強的是切斷第二次解析。三者都對應 [Ch 39](./39-defense-strict-parsing.md) 的「單一真相來源、嚴格解析、減少解析次數」。

這四步走完，你對自己系統的 mXSS 風險就有了和本章兩個 post-mortem 同等深度的分析——差別只在你分析的是自己的程式碼，而且能在修補前就攔下來。

## 踩雷集錦

1. **以為「這是舊版才有的問題」**：Joplin 的 CVE 公告於 2025 年、Trix 的於 2024 年底，都是近期、成熟軟體。mXSS 不是歷史遺跡，是持續產生的一類洞。

2. **以為「有用 sanitizer 就免疫」**：Joplin 有淨化器，照樣中——因為淨化器的註解世界觀和瀏覽器不一致。有淨化器 ≠ 淨化器的世界觀對齊了瀏覽器。

3. **忽略「切換檢視 / 貼上」這種看似無害的動作**：它們背後是一次完整的「序列化 → 重解析」往返，是 mXSS 的標準觸發點。盤點風險時別只看「輸入入口」，要看「內容被重新解析了幾次」。

4. **把 post-mortem 當「看熱鬧」**：這些案例的價值是那條「根因 → 修補 → 偵測 → 修」的鏈。看完要能對自己系統裡的富文字／匯入功能做同樣的分析，否則白讀。

5. **引用版本號不查證**：安全寫作裡版本號、CVE 編號錯了會誤導修補。本章刻意標了來源與「未自行重現」——你引用時也該養成「標來源、標驗證程度」的習慣（這也是本課的認識論紀律）。

6. **以為「剝掉所有註解就天下太平」**：剝註解一刀切掉「註解邊界分歧」這一類，是很好的縱深，但它不處理 Trix 類（往返 / 貼上）、也不處理命名空間逃逸。別把一個對某一類有效的手段，當成對所有 mXSS 都免疫的銀彈——縱深要分層疊，不是一招打天下。

## 進階：把兩案的向量併進你的迴歸集

兩案各貢獻一類必測向量：

- **Joplin 類（註解邊界）**：`<!-->`、`<!--!>`、`<! >`、`<?x ?>`、`<//`、`</ >`、以及它們後面接 `<img src=x onerror=...>` 的組合。對每個跑「淨化 → `parse5` 重解析 → 檢查活節點」。
- **Trix 類（往返/context）**：把一段內容先用 `parse5` 在 `<table>`/`<svg>`/`<math>` context 下解析、序列化（模擬「複製時的序列化」），再把序列化結果餵給你的淨化器、再重解析（模擬「貼上時的重解析」），檢查往返後是否變異。

```javascript
// 模擬「複製（在某 context 序列化）→ 貼上（淨化後重解析）」的兩段式往返
import { parse, parseFragment, serialize } from 'parse5';
function copyThenPaste(frag, srcCtxOpen, srcCtxClose, sanitize){
  const copied = serialize(parse(srcCtxOpen+frag+srcCtxClose))   // 複製：在來源 context 序列化
                   .replace(/<\/?(html|head|body)>/g,'');
  const pasted = serialize(parseFragment(sanitize(copied)));     // 貼上：淨化後瀏覽器重解析
  return { copied, pasted };
}
```

用 identity（不淨化，純看往返形變）跑幾個片段，真實輸出：

```text
片段=<p>x  來源context=<svg>
  複製後序列化: <svg></svg><p>x</p>     ← 複製時 <p> 就逃出了 svg
  貼上後重解析: <svg></svg><p>x</p>

片段=a<td>b  來源context=<table>
  複製後序列化: a<table><tbody><tr><td>b</td></tr></tbody></table>   ← a 被 foster 到 table 前
  貼上後重解析: a<table><tbody><tr><td>b</td></tr></tbody></table>
```

第一行最能說明 Trix 類風險：`<p>x` 本來在 `<svg>` 的命名空間裡（可能被淨化器當 foreign content 而放行某些內容），但「複製時的序列化」就讓 `<p>` 逃到了 svg 外、進了 HTML 命名空間——後續無論怎麼處理，它都已經是 HTML 元素了。複製這一步本身就是一次破壞性往返，這正是貼上管線為什麼比單純的輸入欄位更毒。

接著把 `sanitize` 從 identity 換成**真正的 DOMPurify**，看 Trix 官方修法（「貼上內容過 DOMPurify」）在這條管線上做了什麼：

```javascript
// ch29_paste.mjs — 複製（來源 context 序列化）→ 貼上（DOMPurify 淨化後重解析）
import createDOMPurify from 'dompurify';
import { JSDOM } from 'jsdom';
import { parse, parseFragment, serialize } from 'parse5';
const DP = createDOMPurify(new JSDOM('').window);
const strip = s => s.replace(/<\/?(html|head|body)>/g,'');
const sani = h => DP.sanitize(h);
function copyThenPaste(frag, o, c){
  const copied  = strip(serialize(parse(o+frag+c)));     // 複製
  const cleaned = sani(copied);                          // 貼上時淨化
  const pasted  = serialize(parseFragment(cleaned));     // 瀏覽器重解析
  return { copied, cleaned, pasted };
}
const r = copyThenPaste('<style><img src=x onerror=alert(1)></style>', '<svg>', '</svg>');
console.log('複製後序列化 : ' + r.copied);
console.log('貼上淨化後   : ' + r.cleaned);
console.log('貼上重解析   : ' + r.pasted);
console.log('含活 onerror?: ' + /onerror/i.test(r.pasted));
```

真實輸出（DOMPurify 3.5.2 + parse5）：

```text
複製後序列化 : <svg><style></style></svg><img src="x" onerror="alert(1)">
貼上淨化後   : <svg><style></style></svg><img src="x">
貼上重解析   : <svg><style></style></svg><img src="x">
含活 onerror?: false
```

逐步讀這條鏈：原始片段把 `<img onerror>` 藏在 `<svg>` 裡的 `<style>` raw-text 中（兩層「現在惰性」的保護）；**「複製時的序列化」一步就把兩層保護都拆了**——`<img onerror>` 逃出 svg、也離開 style 的 raw-text 上下文，變成一個帶活 `onerror` 的 HTML `img`。這正是 Trix 類風險的本質：危險在「貼上之前」就已經由複製序列化製造出來。而 DOMPurify 在貼上這一步把 `onerror` 清掉、輸出是不動點（`含活 onerror? false`）——**這就是「貼上管線一律過成熟 DOM 層淨化器」為什麼有效**：它承認往返必然發生，並確保往返後的樹被它審查過。對照上面 identity 版本「什麼都不淨化、任由變異」，差別一目了然。

把這兩類向量固定進 [練習 E](./practice-e-mxss-differ-harness.md) 的 harness，你就有了一份「涵蓋兩個真實 CVE 根因類型」的 sanitizer 迴歸測試。

## 本章重點整理

- Joplin（CVE-2025-24028，修於 3.2.12）：根因是淨化器與瀏覽器對「註解邊界」的規則不一致——[Ch 26](./26-html-tolerant-parsing.md) 改寫點六的真實後果。偵測＝對註解邊界向量集做差分；修補＝對齊世界觀／剝註解／升級。
- Trix（CVE-2024-53847，修於 1.3.3 / 2.1.9）：根因是貼上管線裡的「序列化 → 重解析」往返變異——[Ch 28](./28-mutation-xss.md) 的不動點失敗。偵測＝對所有接受外部 HTML 再塞回 DOM 的路徑做差分；修補＝改用成熟 DOM 層淨化器／減少往返。
- 兩案骨架相同：淨化器與瀏覽器世界觀不一致；修法收斂到「對齊世界觀 + 減少解析次數」。
- 這些是近期、成熟軟體的真實案例，不是歷史邊角。有淨化器 ≠ 安全。
- post-mortem 的用法：把「根因 → 修補 → 偵測 → 修」這條鏈套回你自己的富文字／匯入功能。

## 自我檢核

- [ ] 能說出 Joplin CVE-2025-24028 的根因是哪兩套規則分歧，以及它對應 Ch 26 的哪個改寫點。
- [ ] 能用 `<!-->` abrupt-closing 解釋「淨化器以為是註解、瀏覽器放出活元素」的機制。
- [ ] 能解釋 Trix 的貼上管線為什麼天然是一次「序列化 → 重解析」往返。
- [ ] 能說出兩案各自的修補版本，以及它們共同的根因層修法。
- [ ] 能把兩案的向量類型併進自己的 sanitizer 迴歸集，並說明各測什麼。
- [ ] 能用 `naiveStripComments` 的空字串輸出，解釋「直覺型註解剝除」和瀏覽器在哪裡分岔。
- [ ] 能說出「真 tokenizer 大致對齊、手寫規則才危險」這個誠實補充，以及它如何重新定位 Joplin 類風險的來源。
- [ ] 理解本章「未自行重現、依公開資料」的標註，並能解釋為什麼安全寫作要標驗證程度。

## 延伸閱讀

### 官方 advisory / 漏洞資料庫

- **[Joplin GHSA-5w3c-wph9-hq92 / CVE-2025-24028](https://github.com/laurent22/joplin/security/advisories/GHSA-5w3c-wph9-hq92)**
  - **讀哪裡**：root cause 一句話與受影響版本；對照 OSV 的 [CVE-2025-24028](https://osv.dev/vulnerability/CVE-2025-24028) 看修補版本 3.2.12 與 commit。
  - **和本章的關聯**：案例一的一手來源；註解解析分歧的官方描述。

- **[Trix CVE-2024-53847（GitLab advisory DB）](https://advisories.gitlab.com/npm/trix/CVE-2024-53847/)** 與 GHSA-6vx4-v2jw-qwqh
  - **讀哪裡**：受影響與修補版本、「paste 觸發 XSS + mXSS」的描述。
  - **和本章的關聯**：案例二的一手來源；貼上管線 mXSS。

### 部落格 / 研究

- **[The curious case of copy & paste](https://research.securitum.com/the-curious-case-of-copy-paste/)** — Michał Bentkowski（Securitum）
  - **這篇說什麼**：複製貼上管線的 mXSS，直接對應 Trix 案例的機制。
  - **讀哪裡**：整篇；特別是複製時序列化、貼上時重解析那兩段。
  - **為什麼值得讀**：Trix 類漏洞的通用機制講解，比單一 advisory 更有遷移價值。

### 工具 / 標準

- **[sanitize-html 與 htmlparser2](https://github.com/apostrophecms/sanitize-html)**
  - **讀哪裡**：它如何剝除／保留 comment 與各類節點的設定（`allowedTags`、comment 處理）——理解 Joplin 類淨化器的世界觀從哪裡來。
  - **注意**：本章把「Joplin 用 sanitize-html/htmlparser2」當待查的二手資訊；以你實際依賴的版本與 GHSA 為準。

- **[WHATWG HTML — Tokenization：comment 相關狀態](https://html.spec.whatwg.org/multipage/parsing.html#comment-start-state)**
  - **讀哪裡**：comment start/end、bogus comment、abrupt-closing-of-empty-comment 幾個 state——`<!-->` 為什麼立刻閉合、`<!x>`/`<?...>` 為什麼變偽註解，都在這裡。
  - **前提**：先跑過本章 `ch29_naive.mjs`，帶著「為什麼直覺剝除器會錯」的問題來讀。
  - **學什麼**：瀏覽器判定註解邊界的權威規則，是你寫差分向量集與審查淨化器時的對照基準。

下一章把 DOMPurify 的繞過史當成一個「模式」來看：為什麼繞過會一再出現，以及一份可操作的 sanitizer 安全設定 checklist。

→ [Ch 30 DOMPurify 繞過史與防禦](./30-dompurify-bypass-defense.md)
