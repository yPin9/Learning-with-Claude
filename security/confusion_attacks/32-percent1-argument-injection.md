# Ch 32 — %1 替換與參數注入（Electron／Chromium）

> **目標**：理解 OS 喚起 app 時用命令列模板替換 URL（Windows 的 `%1`）如何在 URL 含引號時被拆成額外的命令列參數，以及瀏覽器與各框架用什麼修補、你該怎麼稽核與設定。

> **本章定位**：導讀 + 偵測/修補。機制與防禦為主，不提供可運作注入 payload。接續 [Ch 31](./31-protocol-handler-surface.md)。

## 為什麼需要這個？

[Ch 31](./31-protocol-handler-surface.md) 說 OS 依註冊的命令列模板把 URL 塞給 app。Windows 的註冊常長這樣：

```text
"C:\Path\SomeApp.exe" "%1"
```

`%1` 會被整段 URL 取代。問題和 [Ch 7](./07-command-line-parsing.md)、[Ch 9](./09-argument-injection.md) 講的命令列拆字一模一樣：如果 URL 裡含有引號，而替換是**字串層面的文字取代**，拆出來的 `argv` 可能比預期多——多出來的部分就成了注入給 app 的額外命令列參數。對 Electron／Chromium 類 app，額外的參數可能是會改變行為的 switch。

## 先建立直覺

```text
   模板：     "SomeApp.exe" "%1"
   URL：      someapp://foo" --some-switch "bar
   文字替換後："SomeApp.exe" "someapp://foo" --some-switch "bar"
                                           └── 被拆成獨立參數 ──┘
```

一個本該是「單一 URL 參數」的位置，因為引號破壞了引用，變成「URL + 一個額外 switch」。這就是 [Ch 9](./09-argument-injection.md) 的參數注入，只是輸入來源換成了 URL scheme。

## 核心機制與現代修補

這條路之所以今天沒那麼好走，是因為多層修補疊加（**理解這些修補 = 知道該確保哪些防線在位**）：

- **瀏覽器百分比編碼**：現代 Chromium／Firefox 在把 URL 交給外部 handler 前，會對 URL 做百分比編碼（Chromium issue 785809），引號之類會變成 `%22`，於是不再能破壞引用。**但**：不經過瀏覽器的喚起路徑（例如直接在 Win+R 輸入、或某些程式用自己的方式喚起）可能跳過這層編碼。
- **框架層的參數檢查**：Electron 加了 `CheckCommandLineArguments`／相關機制，會擋掉在 URL-like 參數之後出現的危險 switch；較新版本更進一步拒絕任何出現在 URL-like 參數之後的參數（相關 PR）。
- **app 自行防護**：app 可在收到喚起時檢查 `process.argv`，拒絕非預期的 switch。

影響等級：若注入到的是會載入遠端資源或改變安全邊界的 switch，最終可達 **RCE**；多數情境是 1-click（使用者按了開啟）。

## 怎麼偵測

1. **稽核命令列模板**：對每個註冊的 scheme，確認模板把 URL 參數用引號正確包住，且 app 不依賴「只會有一個參數」的假設。
2. **程序啟動監控**：用 Process Monitor 過濾 "Process Start"，實際喚起時看傳入的完整命令列，確認沒有被拆出額外參數。
3. **版本盤點**：Electron／Chromium runtime 版本是否含上述修補；過舊的要升級。
4. **喚起路徑盤點**：是否存在不經瀏覽器編碼的喚起方式（內部工具、腳本），那些是漏網路徑。

### 實際偵測：命令列模板引用檢查器

第 1 點可以直接做成可跑的檢查。把你從註冊表（`HKCR\<scheme>\shell\open\command`）撈到的命令列模板餵進來，判斷 `%1` 有沒有被雙引號正確包住——沒包住的，URL 裡的空白/引號就能拆出額外參數：

```python
import re
def template_safe(tmpl: str):
    issues = []
    for m in re.finditer(r'%1', tmpl):
        before = tmpl[:m.start()]
        if before.count('"') % 2 == 1:   # %1 前方未閉合的雙引號數為奇數 → 在引號內
            continue
        issues.append(m.start())
    return (len(issues) == 0, issues)
```

對四種模板的**實際輸出**：

```text
正確引用             safe=True  tmpl="C:\Apps\Foo\foo.exe" "%1"
未引用 %1           safe=False tmpl="C:\Apps\Foo\foo.exe" %1
未引用（帶旗標）         safe=False tmpl="C:\Apps\Bar\bar.exe" --url=%1
正確引用（帶旗標）        safe=True  tmpl="C:\Apps\Baz\baz.exe" --open "%1"
```

重點：`"%1"`（有引號）安全，`%1` 與 `--url=%1`（無引號）不安全。但**引號只是必要條件不是充分條件**——即使 `"%1"` 引好了，URL 內若含 `"` 仍可能在某些拆字器下破壞引用（這正是為什麼瀏覽器百分比編碼與 app 端驗 `argv` 兩道都要在）。這支檢查器抓的是「連引號都沒加」這種一眼可見的體質，是稽核的第一道粗篩。

## 怎麼修

- **升級 Electron／Chromium runtime** 到含參數檢查與編碼修補的版本。
- **app 啟動時驗證 `argv`**：只接受預期的 URL 參數，遇到非預期 switch 直接拒絕或忽略。
- **命令列模板正確引用**，不要讓 URL 直接影響參數邊界。
- **結構化處理**：收到 URL 後用 `new URL()` 解析取具名欄位，不要把整段命令列當控制來源。
- **縱深**：Electron 開啟 sandbox 與 contextIsolation（[Ch 33](./33-electron-trust-model.md)），即使注入也縮小可達能力。

## 踩雷集錦

1. **以為瀏覽器編碼就萬無一失**：非瀏覽器喚起路徑可能跳過它；別把單一防線當全部。
2. **app 不檢查 `argv`**：把「只會有一個 URL 參數」當成理所當然，正是被注入時沒有第二道防線的原因。
3. **runtime 版本過舊**：框架層的參數檢查是重要防線，不升級等於少一層。
4. **把這個和 HTTP 輸入分開想**：它本質就是 [Ch 9](./09-argument-injection.md) 的參數注入，只是來源是 URL scheme，防法同源。

## 本章重點整理

- `%1` 文字替換 + URL 含引號 → argv 被拆出額外參數 = 參數注入，來源是 URL scheme。
- 現代防線多層：瀏覽器百分比編碼、框架參數檢查、app 自驗 argv；要確保三者都在位。
- 修補核心：升級 runtime + app 驗 argv + 模板正確引用 + 結構化解析 + sandbox 縱深。

## 自我檢核

- [ ] 能把本章的注入對應回 [Ch 9](./09-argument-injection.md) 的命令列參數注入
- [ ] 說得出三層現代防線分別擋在哪、哪種喚起路徑可能繞過瀏覽器那層
- [ ] 知道怎麼用程序監控確認喚起時沒有被拆出額外參數
- [ ] 能說出 app 端「驗 argv」具體要做什麼

## 延伸閱讀

- **[Protocol Handler 攻擊面（DEVCORE）](https://devco.re/blog/2026/12/16/protocol-handler-attack-surface-one-idea-10-plus-rces/)** — maple / Shaolin
  - **讀哪裡**：講 `%1` 替換與 Electron 參數注入、以及 Electron 後續 PR 修補的段落
  - **和本章的關聯**：本章是其防禦面整理
- **[Electron Security — Checklist](https://www.electronjs.org/docs/latest/tutorial/security)**
  - **讀哪裡**：處理深度連結與 `app.setAsDefaultProtocolClient` 的安全注意事項
  - **和本章的關聯**：app 端驗 argv 與安全喚起的官方建議
- **[Chromium issue 785809（external protocol URL encoding）](https://bugs.chromium.org/p/chromium/issues/detail?id=785809)**
  - **讀哪裡**：瀏覽器對外部協定 URL 編碼的討論
  - **前提**：理解這層修補的邊界（哪些路徑不經過它）

下一章從「參數」進到更深的信任模型：Electron app 把網頁內容與本機能力混在一起時，`file://` 的 origin 怎麼塌縮成同源。

→ [Ch 33 Electron 信任模型與 file:// origin collapse](./33-electron-trust-model.md)
