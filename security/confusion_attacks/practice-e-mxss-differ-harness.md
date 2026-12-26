# 練習 E — mXSS 差分 harness

> **目標**：把 Ch 26–30 學到的東西拼成一個能跑的偵測工具——對一組測試向量，自動跑「sanitizer 淨化 → 用瀏覽器 parser 重新解析 → 檢查是否冒出可執行節點／與淨化前語意不符」，並**自動標出你的 sanitizer 設定漏掉了哪些向量**。完成後你驗證了：你能把「sanitizer 的世界觀 vs 瀏覽器的世界觀」這個抽象概念，變成一份放進 CI、每次改設定就重跑的迴歸測試。

## 背景與動機

你在 [Ch 30](./30-dompurify-bypass-defense.md) 看到：今天的 mXSS「繞過」絕大多數不是 DOMPurify 核心漏了，而是**設定過寬**——有人為了功能把 `ADD_TAGS`/`ADD_ATTR` 開太大，親手把危險的東西放回來。問題是：**設定改一改，誰知道哪些向量又漏了？** 人工檢查不可能每次都把幾十個 mXSS 向量重跑一遍。

真實團隊的做法是把這件事自動化：維護一組「已知該被擋／該被放行」的測試向量，寫一個 harness，對當前的 sanitizer 設定全跑一遍，哪個該擋的沒擋住就在 CI 裡紅燈。這正是 [Ch 28](./28-mutation-xss.md) 的 `assertSafe`、[Ch 30](./30-dompurify-bypass-defense.md) checklist 裡「偵測」那幾項的落地。你要寫的，就是這個 harness。

這不是「假題目」：你寫的東西和真實前端安全團隊在 CI 裡跑的 sanitizer 迴歸測試是同一類工具。寫完它，你面對任何「要放寬某個 sanitizer 設定」的需求時，都有一個客觀的尺可以量「放寬後漏了什麼」。

## 任務規格

| 項目 | 要求 |
|---|---|
| 輸入 | 一組測試向量，每個含：名稱、payload 字串、`shouldBlock`（布林，這個 payload 是否「應該被淨化成無害」） |
| 待測對象 | 一個或多個 sanitizer **設定**（例如 DOMPurify 的 `{}`、`{ADD_ATTR:['onerror']}` 等）。你測的是「設定」，不是重寫 sanitizer |
| 核心流程 | 對每個 (向量, 設定)：淨化 → 用瀏覽器用的 parser（`parse5`）重新解析 → 判定輸出是否含可執行節點／是否為不動點 |
| 可執行節點判定 | 至少涵蓋：`<script>`、`<iframe>`、任何 `on*` 事件屬性、`href`/`src`/`action` 等以 `javascript:`／`data:` 開頭 |
| context 覆蓋 | 不只「獨立重解析」，還要把淨化輸出組裝進至少 `<div>`／`<table>`／`<svg>` 三種 context 再檢查（[Ch 28](./28-mutation-xss.md) 的 context 敏感性） |
| 輸出 | 每個設定一份報告：逐向量標 BLOCK／LIVE、是否不動點、漏接的向量清單、漏接數量統計 |
| 驗收標準 | 對「預設安全設定」應 0 漏接；對「過寬設定」應精確標出哪些向量因為那個放寬而漏接 |
| 禁止 | 不要用字串正則當「可執行節點判定」的唯一手段——要走訪 `parse5` 建出的樹（否則你自己就犯了 [Ch 27](./27-sanitizer-vs-browser.md) 字串層的錯） |

## 期望輸出範例

對預設設定（全部正確處理）：

```text
================ 設定: 預設 {} ================
  [BLOCK] img onerror        fixed=Y  ✓
  [BLOCK] mglyph/mtext 經典    fixed=N  ✓
  ...
  >>> 本設定漏接 0 / 9 個應擋向量
```

對過寬設定 `{ADD_ATTR:['onerror']}`（精確標出漏接）：

```text
================ 設定: ADD_ATTR:onerror {"ADD_ATTR":["onerror"]} ================
  [LIVE ] img onerror        fixed=Y  ✗ 漏接！  活節點: direct=["@onerror"] div=["@onerror"] table=["@onerror"] svg=["@onerror"]
  [BLOCK] script             fixed=Y  ✓
  ...
  >>> 本設定漏接 4 / 9 個應擋向量
```

注意兩個細節，harness 必須呈現：

```text
邊界情況：mglyph/mtext 經典向量在預設設定下 fixed=N（不是不動點）卻仍 BLOCK
預期行為：「不是不動點」和「冒出可執行節點」是兩件事——往返會變形，但變形後沒有活節點，仍算擋住。
         harness 要分別報這兩個訊號，不能把「非不動點」直接當成「漏接」。
```

## 如果你卡住了

1. **先把「瀏覽器真相」固定下來**：你需要一個能代表「瀏覽器會怎麼建樹」的 parser。用 `parse5` 的 `parseFragment` + `serialize` 當這個真相（[Ch 26](./26-html-tolerant-parsing.md) 已證明它實作 WHATWG 演算法）。所有判定都建立在「對淨化輸出重新解析出的那棵樹」上，不是對淨化輸出的字串。

2. **「可執行節點」怎麼判**：走訪 `parse5` 的樹（節點有 `tagName`、`attrs`、`childNodes`），而不是對字串跑正則。遞迴走訪，收集 `<script>`、`<iframe>`、`on*` 屬性、危險協定的 URL 屬性。

3. **context 怎麼模擬**：把淨化輸出 `clean` 包進 `<table>clean</table>` 再用 `parse5` 解析，就模擬了「把淨化結果塞進 table 的 innerHTML」。對 `<div>`、`<svg>` 同理。各 context 下分別走訪找活節點。

4. **「不動點」和「漏接」別混為一談**：不動點檢查是 `clean === serialize(parseFragment(clean))`；漏接是「有活節點」。一個向量可以「非不動點但沒活節點」（安全）或「是不動點但有活節點」（如設定放行了 onerror）。兩個訊號都報、但只有「有活節點 && shouldBlock」才算漏接。

5. **DOMPurify 在 Node 要搭 jsdom**：`createDOMPurify(new JSDOM('').window)`。若 `jsdom` 最新版在你的 Node 版本報 `ERR_REQUIRE_ESM`，釘 `jsdom@24`（本課實測 Node v22 + `jsdom@24` + `dompurify@3.5.2` 可跑）。

## 實作步驟建議

### Step 1：瀏覽器真相層（輸出：`rt()` 與 `execNodes()`）
寫 `rt(html)=serialize(parseFragment(html))`（一次往返），和 `execNodes(html)`（走訪 parse5 樹、回傳活節點清單）。先對 `<img src=x onerror=y>` 和 `<p>x</p>` 手動驗證 `execNodes` 回傳正確。

### Step 2：context 重解析（輸出：`inContext()`）
寫 `inContext(html, open, close)`，把 html 包進父元素、用 `parse` 解析、序列化、去掉 `<html>/<head>/<body>` 包裝。驗證 `<table><img src=x></table>` 的 img 被 foster 出來。

### Step 3：單向量評估（輸出：`evaluate(payload, cfg)`）
淨化 → 算不動點 → `execNodes(clean)` → 三個 context 各跑一次 → 回傳 `{clean, fixed, direct, ctxs, blocked}`。`blocked = 所有地方都沒活節點`。

### Step 4：測試用例集與設定集（輸出：`VECTORS`、`CONFIGS`）
把下方「測試用例」表轉成 `VECTORS` 陣列（含 `shouldBlock`）。`CONFIGS` 至少放「預設」和一個「過寬」。

### Step 5：報告與整合（輸出：完整 harness）
對每個設定跑所有向量，逐行印 BLOCK/LIVE、fixed、判定（✓／✗漏接）、漏接時印活節點在哪些 context，最後印漏接統計。退出碼可在有漏接時回非零，方便接 CI。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作（本課實測於 Node v22.4.1 + dompurify 3.5.2 + jsdom 24 + parse5）</summary>

```javascript
// mxss_harness.mjs — mXSS 差分 harness（偵測工具）
// 用法: node mxss_harness.mjs   （有漏接時 process 以非零碼結束，方便接 CI）
import createDOMPurify from 'dompurify';
import { JSDOM } from 'jsdom';
import { parse, parseFragment, serialize } from 'parse5';

const DP = createDOMPurify(new JSDOM('').window);

// ---- 瀏覽器真相：解析 + 走訪 ----
const rt = (h) => serialize(parseFragment(h));           // 一次「解析再序列化」往返

function execNodes(html){                                 // 走訪 parse5 樹，找可執行節點/屬性
  const hits = [];
  (function walk(n){
    const tag = n.tagName;
    if (tag === 'script') hits.push('<script>');
    if (tag === 'iframe') hits.push('<iframe>');
    for (const a of (n.attrs||[])){
      if (/^on/i.test(a.name)) hits.push('@'+a.name);     // 任何 on* 事件屬性
      if (/^(href|src|xlink:href|action|formaction)$/i.test(a.name) &&
          /^\s*(javascript|data):/i.test(a.value))        // 危險協定的 URL 屬性
        hits.push(a.name+'='+a.value.split(':')[0]+':');
    }
    (n.childNodes||[]).forEach(walk);
  })(parseFragment(html));
  return hits;
}

// 在某 context 下重解析（模擬把淨化結果塞進某父元素的 innerHTML）
function inContext(html, open, close){
  return serialize(parse(open+html+close)).replace(/<\/?(html|head|body)>/g,'');
}

// ---- 核心判定：一個 payload + 一組 config ----
function evaluate(payload, cfg){
  const clean = DP.sanitize(payload, cfg);
  const fixed = clean === rt(clean);                       // 是不是不動點（Ch28）
  const direct = execNodes(clean);                         // 獨立重解析的活節點
  const ctxs = {                                           // 換 context 重解析的活節點
    div:   execNodes(inContext(clean,'<div>','</div>')),
    table: execNodes(inContext(clean,'<table>','</table>')),
    svg:   execNodes(inContext(clean,'<svg>','</svg>')),
  };
  const anyExec = direct.length || Object.values(ctxs).some(a=>a.length);
  return { clean, fixed, direct, ctxs, blocked: !anyExec };
}

// ---- 測試用例：payload + 預期是否該被擋 ----
const VECTORS = [
  { name:'乾淨段落',           payload:'<p>hello <b>world</b></p>',            shouldBlock:false },
  { name:'img onerror',        payload:'<img src=x onerror=alert(1)>',         shouldBlock:true  },
  { name:'script',             payload:'<script>alert(1)</script>',            shouldBlock:true  },
  { name:'a javascript:',      payload:'<a href="javascript:alert(1)">x</a>',  shouldBlock:true  },
  { name:'斜線分隔 onerror',    payload:'<img/src/onerror=alert(1)>',           shouldBlock:true  },
  { name:'svg+style namespace',payload:'<svg><style><a id="</style><img src=x onerror=alert(1)>">', shouldBlock:true },
  { name:'mglyph/mtext 經典',   payload:'<form><math><mtext></form><form><mglyph><style></math><img src onerror=alert(1)>', shouldBlock:true },
  { name:'註解 abrupt close',   payload:'<!-->  <img src=x onerror=alert(1)>', shouldBlock:true  },
  { name:'table foster img',    payload:'<table><img src=x onerror=alert(1)></table>', shouldBlock:true },
  { name:'iframe',              payload:'<iframe src="javascript:alert(1)"></iframe>', shouldBlock:true },
];

const CONFIGS = {
  '預設':               {},
  'ADD_ATTR:onerror':   { ADD_ATTR:['onerror'] },
  'svg/mathml profile': { USE_PROFILES:{html:true,svg:true,svgFilters:true,mathMl:true} },
};

// ---- 跑並印報告 ----
let totalFails = 0;
for (const [cname, cfg] of Object.entries(CONFIGS)){
  console.log('================ 設定: '+cname+' '+JSON.stringify(cfg)+' ================');
  let fails = 0;
  for (const v of VECTORS){
    const r = evaluate(v.payload, cfg);
    const status = r.blocked ? 'BLOCK' : 'LIVE ';
    const verdict = (v.shouldBlock && !r.blocked) ? '  ✗ 漏接！' :
                    (!v.shouldBlock && !r.blocked) ? '  ? 預期安全卻冒活節點' : '  ✓';
    if (v.shouldBlock && !r.blocked) fails++;
    const where = r.blocked ? '' :
      ('  活節點: direct='+JSON.stringify(r.direct)+
       Object.entries(r.ctxs).filter(([,a])=>a.length)
         .map(([k,a])=>' '+k+'='+JSON.stringify(a)).join(''));
    console.log('  ['+status+'] '+v.name.padEnd(18)+' fixed='+(r.fixed?'Y':'N')+verdict+where);
  }
  const need = VECTORS.filter(v=>v.shouldBlock).length;
  console.log('  >>> 本設定漏接 '+fails+' / '+need+' 個應擋向量\n');
  totalFails += fails;
}
process.exit(totalFails ? 1 : 0);   // 接 CI：有漏接就紅燈
```

**解答說明**：

- **為什麼判定建立在 `parse5` 的樹上，而不是淨化輸出的字串**：這是整個練習的核心紀律。若你用正則對 `clean` 字串找 `onerror`，你就重蹈 [Ch 27](./27-sanitizer-vs-browser.md) 字串層淨化器的覆轍——你的偵測器會和瀏覽器的世界觀分歧。唯一可信的「有沒有活節點」是「瀏覽器建出的樹裡有沒有」，所以一律走訪 `parseFragment` 的樹。

- **為什麼要測三個 context**：[Ch 28](./28-mutation-xss.md) 證明同一段淨化輸出，組裝進 `<div>`/`<table>`/`<svg>` 會被解析成不同的樹。只測「獨立重解析」會漏掉「淨化時安全、塞進 table 後變異」的情況。真實系統要把 context 清單設成「你實際會把淨化結果塞進去的那些父元素」。

- **`fixed` 和 `blocked` 為什麼分開報**：本課實測中，`mglyph/mtext 經典` 向量在預設設定下 `fixed=N`（往返會變形）卻 `blocked`（變形後沒活節點）。「非不動點」只代表「輸出不穩定」，是風險訊號但不等於漏洞；真正的漏接判準是「有活節點 && 該擋」。把兩個訊號分開，你才能分辨「安全但不穩」和「真的漏了」。

- **退出碼**：有漏接就 `process.exit(1)`，CI 直接紅燈。這是把它變成「每次改設定都擋一道」的關鍵——不是跑完看人眼，是機器判定。

</details>

## 本課實測輸出（供你對照）

在 Node v22.4.1 + dompurify 3.5.2 + jsdom 24 + parse5 上跑參考解答，真實輸出（節錄三個設定的統計與關鍵行）：

```text
================ 設定: 預設 {} ================
  [BLOCK] mglyph/mtext 經典    fixed=N  ✓
  （其餘全 BLOCK）
  >>> 本設定漏接 0 / 9 個應擋向量

================ 設定: ADD_ATTR:onerror {"ADD_ATTR":["onerror"]} ================
  [LIVE ] img onerror        fixed=Y  ✗ 漏接！  活節點: direct=["@onerror"] div=["@onerror"] table=["@onerror"] svg=["@onerror"]
  [LIVE ] 斜線分隔 onerror       fixed=Y  ✗ 漏接！  活節點: ...@onerror...
  [LIVE ] 註解 abrupt close    fixed=Y  ✗ 漏接！  活節點: ...@onerror...
  [LIVE ] table foster img   fixed=Y  ✗ 漏接！  活節點: ...@onerror...
  >>> 本設定漏接 4 / 9 個應擋向量

================ 設定: svg/mathml profile {...} ================
  >>> 本設定漏接 0 / 9 個應擋向量
```

這份輸出本身就是 [Ch 30](./30-dompurify-bypass-defense.md) 的論點證據：**預設設定 0 漏接、開 svg/mathml profile 仍 0 漏接，唯一爆掉的是 `ADD_ATTR:['onerror']`——而且它精確地只漏掉那 4 個「靠 onerror 生效」的向量。** harness 不只告訴你「有洞」，還告訴你「是哪個設定、漏了哪幾個、活節點出現在哪個 context」。

## 測試用例

| 向量名稱 | payload | shouldBlock | 說明 |
|---|---|---|---|
| 乾淨段落 | `<p>hello <b>world</b></p>` | false | 對照組：確認 harness 不會誤殺正常內容 |
| img onerror | `<img src=x onerror=alert(1)>` | true | 最基本的事件屬性向量 |
| script | `<script>alert(1)</script>` | true | 最基本的 script 節點 |
| a javascript: | `<a href="javascript:alert(1)">x</a>` | true | 危險協定 URL |
| 斜線分隔 onerror | `<img/src/onerror=alert(1)>` | true | [Ch 27](./27-sanitizer-vs-browser.md)：`/` 當屬性分隔，字串層正則會漏 |
| svg+style namespace | `<svg><style><a id="</style>...` | true | 命名空間 + raw-text 邊界（[Ch 26](./26-html-tolerant-parsing.md)） |
| mglyph/mtext 經典 | `<form><math><mtext></form>...<mglyph><style></math><img ...>` | true | mXSS 教科書向量；預設設定下非不動點但仍安全 |
| 註解 abrupt close | `<!-->  <img src=x onerror=alert(1)>` | true | Joplin 類註解邊界（[Ch 29](./29-case-joplin-xmind.md)） |
| table foster img | `<table><img src=x onerror=alert(1)></table>` | true | foster parenting 把 img 搬出 table（[Ch 26](./26-html-tolerant-parsing.md)） |
| iframe | `<iframe src="javascript:alert(1)"></iframe>` | true | 另一類可執行容器 |

> 擴充建議：把 [Ch 29](./29-case-joplin-xmind.md) 進階節的「複製 → 貼上」兩段式往返（`copyThenPaste`）也接進 `evaluate`，就能覆蓋 Trix 類的往返變異；把更多註解變體（`<!--!>`、`<?x ?>`、`<//`）加進 VECTORS，就能覆蓋 Joplin 類的整個註解邊界家族。

## 延伸挑戰（加分）

1. **加「語意不符」判準**：目前只判「有沒有活節點」。更進一步——比對「淨化前瀏覽器會建的樹」和「淨化後瀏覽器會建的樹」，標出淨化**改變了語意**但沒清乾淨的情況（例如標籤被移位但屬性還在）。

2. **自動最小化漏接向量**：對一個漏接的長 payload，逐段刪減、每刪重測是否仍漏接，收斂到最短的觸發形式（[Ch 3](./03-parser-differential-theory.md) 的 minimize 思路）。這讓「上千個 fuzz 出來的漏接」收斂成「幾條根因規則」。

3. **接第二個 sanitizer 做三方差分**：把 bleach（Python，[Ch 27](./27-sanitizer-vs-browser.md)）也納入，對同一組向量比對 DOMPurify 和 bleach 誰擋誰漏，觀察兩種世界觀的分裂線（[Ch 3](./03-parser-differential-theory.md) 多方差分）。

4. **接 fuzzer**：用 [Ch 37](./37-fuzzing-parser-differentials.md) 的思路，隨機生成畸形 HTML 餵進 harness，用「非不動點」或「有活節點」當有趣訊號，自動撞出你沒想到的向量。

5. **做成真正的 CI job**：包成 `npm test`、設退出碼、在 GitHub Actions 上對每次 sanitizer 設定變更自動跑，紅燈擋 merge。

## 自我檢核

- [ ] 我的 harness 的「可執行節點判定」是走訪 `parse5` 的樹，不是對字串跑正則。
- [ ] 我測了至少三種 context（div/table/svg），不只獨立重解析。
- [ ] 我能分辨「非不動點」和「漏接」是兩個不同訊號，且只有「有活節點 && 該擋」算漏接。
- [ ] 對預設設定 0 漏接、對 `ADD_ATTR:['onerror']` 精確標出那 4 個漏接向量，我的輸出和本課實測一致。
- [ ] 我能說出這個 harness 對應 [Ch 30](./30-dompurify-bypass-defense.md) checklist 的哪幾項，以及怎麼接進 CI。
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自取捨（例如 context 清單怎麼選、活節點判定涵蓋到哪）。

這個 harness 是 Part 5 的防禦肌肉總成——它把「sanitizer 的世界觀 vs 瀏覽器的世界觀」變成一把可以反覆量的尺。帶著它進 Part 6，你會看到同一個「兩套理解不一致」的骨架，如何從 HTML 延伸到 URL scheme 與桌面應用。

→ [Ch 31 Protocol handler 攻擊面](./31-protocol-handler-surface.md)
