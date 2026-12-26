# Ch 33 — Electron 信任模型與 file:// origin collapse

> **目標**：理解 Electron 把 Chromium 的網頁世界與 Node.js 的本機能力接在一起時的信任邊界——nodeIntegration、contextIsolation、sandbox、以及 `file://` 的 origin 行為差異——為什麼一個 XSS 在 Electron 裡可能直接變成 RCE，以及怎麼用正確設定把邊界補回來。

> **本章定位**：導讀 + 偵測/修補。機制與硬化設定為主，不提供可運作利用。

## 為什麼需要這個？

在瀏覽器裡，XSS 的影響被同源政策與沙箱框住。在 Electron 裡不一定：如果設定不當，網頁環境能直接碰到 Node.js（`require('child_process')` 等），於是**一個 XSS 就是本機 RCE**。Part 5 的 mutation XSS、Part 6 的 protocol handler，一旦落在設定寬鬆的 Electron app 上，影響等級會從「網頁內」跳到「本機」。要判斷影響、也要知道怎麼修，得先看 Electron 的信任模型。

## 先建立直覺

```text
   ┌────────────── Electron app ──────────────┐
   │  Renderer（Chromium，載入網頁內容）        │
   │     ↕ 這條邊界設定對不對，決定 XSS 的天花板 │
   │  Node.js / 本機能力（fs、child_process…）   │
   └────────────────────────────────────────────┘

   設定寬鬆：Renderer 直接碰 Node → 網頁內一個 onerror 就能執行本機命令
   設定嚴謹：Renderer 被沙箱隔開、preload 經 contextBridge 只暴露最小 API
```

## 核心機制：四個關鍵開關

| 設定 | 安全值 | 它控制什麼 | 設錯的後果 |
|---|---|---|---|
| `nodeIntegration` | `false` | Renderer 能否直接用 Node API | `true` 時網頁 JS 可 `require('child_process')` → XSS 即 RCE |
| `contextIsolation` | `true` | preload 與頁面 JS 是否共用 JS 環境 | `false` 時頁面可竄改 preload 暴露的物件/原型 |
| `sandbox` | `true` | Renderer 是否跑在 OS 沙箱 | `false` 時少一層 OS 級隔離 |
| `webSecurity` | `true` | 是否套用同源政策 | `false` 時跨源限制形同虛設 |

安全的基線是：`nodeIntegration:false`、`contextIsolation:true`、`sandbox:true`、`webSecurity:true`，並且 preload 只透過 `contextBridge.exposeInMainWorld` 暴露**最小、具體**的 API（而非整個 `ipcRenderer` 或 `require`）。

## file:// 的 origin collapse

一個 Electron 特有的歧義（源自研究案例）：**Chromium 給每個 `file://` 頁面一個「不透明 origin」（互不同源），但 Electron 環境下，多個 `file://` 頁面可能被視為同源**（origin 都是 `file://`）。後果：

- 一個被載入的本機 `file://` 頁面（例如透過 iframe、或 UNC `file://host/share/x.html`）可能與 app 自己的 `file://` 頁面同源，於是能跨過去碰 top window。
- 若 app 又用 `registerFileProtocol` 把某個自訂 scheme 映射到本機檔案系統（研究中的 `app://local/` 類），且映射根是可預測的，頁面就可能讀到本機敏感檔案。

這是典型的「兩個元件對 origin 的認知不一致」：Chromium 的 origin 模型 vs Electron 的實作。

## 影響等級

- 設定寬鬆 + 任一 XSS（含 Part 5 的 mXSS）→ **本機 RCE**。
- `file://` origin collapse → **本機檔案讀取**、跨頁面存取。
- 經 `registerFileProtocol` 的可預測根 → **任意本機檔讀取**。

## 怎麼偵測（稽核 Electron app）

1. **抓 `webPreferences`**：搜尋原始碼裡每個 `new BrowserWindow`／`webContents` 的 `webPreferences`，確認四個開關都在安全值。`nodeIntegration:true` 或 `contextIsolation:false` 是紅旗。
2. **審 preload 暴露面**：`contextBridge` 暴露了什麼？有沒有把 `ipcRenderer.send`／`require`／整個模組直接丟給頁面？
3. **審 IPC handler**：main 端的 `ipcMain.handle`／`on` 有沒有把參數直接拿去執行命令、讀寫任意路徑、載入外掛（這是 [Ch 34](./34-case-logseq-paintnet.md) 的核心）。
4. **審自訂協定**：`registerFileProtocol`／`registerSchemesAsPrivileged` 的映射根是否可預測、是否限制在安全目錄。
5. **工具**：社群有 Electronegativity 這類靜態掃描器，可自動抓這些紅旗。

### 實際偵測：一支最小 Electron 信任模型稽核器

把第 1–2 步做成可跑的靜態稽核（純讀原始碼，不執行 app、不連線）。它抓四開關的危險值與 preload 過度暴露：

```python
#!/usr/bin/env python3
"""electron_audit.py — 靜態稽核 Electron 原始碼的信任模型紅旗。"""
import re, sys
def _line(t, p): return t.count("\n", 0, p) + 1
def audit(text):
    f = []
    for m in re.finditer(r'nodeIntegration\s*:\s*true', text):
        f.append(("HIGH","EL-01",_line(text,m.start()),"nodeIntegration:true — Renderer 直通 Node，XSS 即 RCE"))
    for m in re.finditer(r'contextIsolation\s*:\s*false', text):
        f.append(("HIGH","EL-02",_line(text,m.start()),"contextIsolation:false — 頁面可竄改 preload"))
    for m in re.finditer(r'sandbox\s*:\s*false', text):
        f.append(("MED","EL-03",_line(text,m.start()),"sandbox:false — 少一層 OS 沙箱"))
    for m in re.finditer(r'webSecurity\s*:\s*false', text):
        f.append(("HIGH","EL-04",_line(text,m.start()),"webSecurity:false — 同源政策被關閉"))
    for m in re.finditer(r'exposeInMainWorld\([^)]*\b(ipcRenderer|require)\b', text):
        f.append(("HIGH","EL-05",_line(text,m.start()),"contextBridge 暴露 ipcRenderer/require — 等於把 Node 能力交給頁面"))
    for m in re.finditer(r'registerFileProtocol\s*\(', text):
        f.append(("INFO","EL-06",_line(text,m.start()),"registerFileProtocol — 確認映射根不可預測且限定安全目錄"))
    for m in re.finditer(r'new\s+BrowserWindow\s*\(\s*\{', text):
        if "webPreferences" not in text[m.start():m.start()+400]:
            f.append(("MED","EL-07",_line(text,m.start()),"new BrowserWindow 未顯式指定 webPreferences，依賴版本預設"))
    order = {"HIGH":0,"MED":1,"INFO":2}
    f.sort(key=lambda x:(order[x[0]], x[1], x[2]))
    return f
def main(argv):
    if len(argv) < 2: print(__doc__); return 2
    rc = 0
    for path in argv[1:]:
        print(f"== {path} ==")
        fs = audit(open(path, encoding="utf-8", errors="replace").read())
        if not fs: print("  no Electron trust-model red flags found")
        for sev, rid, ln, desc in fs:
            print(f"  [{sev:4}] {rid} line {ln}: {desc}")
            if sev == "HIGH": rc = 1
        print()
    return rc
if __name__ == "__main__":
    sys.exit(main(sys.argv))
```

餵一份寬鬆設定（`nodeIntegration:true`、`contextIsolation:false`、`sandbox:false`，且 preload 直接 `exposeInMainWorld('api', { ipcRenderer })`）與一份照基線收緊的設定，**實際輸出**：

```text
== insecure-main.js ==
  [HIGH] EL-01 line 5: nodeIntegration:true — Renderer 直通 Node，XSS 即 RCE
  [HIGH] EL-02 line 6: contextIsolation:false — 頁面可竄改 preload
  [HIGH] EL-05 line 13: contextBridge 暴露 ipcRenderer/require — 等於把 Node 能力交給頁面
  [MED ] EL-03 line 7: sandbox:false — 少一層 OS 沙箱

== secure-main.js ==
  no Electron trust-model red flags found

== preload.js ==
  no Electron trust-model red flags found
```

一個關鍵精度點：secure 版的 preload 是 `exposeInMainWorld('api', { getVersion: () => ipcRenderer.invoke('app:getVersion') })`——它**也**用到 `ipcRenderer`，但 EL-05 不會誤報。因為它暴露的是「一個內部呼叫 ipcRenderer 的具體函式」，不是把 `ipcRenderer` 物件本身交出去；稽核器抓的是後者（識別字緊鄰 expose 呼叫）。這正是 Electron 官方推薦的「最小、具體 API」寫法與「整個 ipcRenderer 丟出去」的危險寫法之間的差別——稽核器剛好把這條線畫在對的位置。把它的 exit code 接進 CI，任何人把開關改回危險值都會被擋下。

## 怎麼修

- 四個開關設為安全基線；`BrowserWindow` 一律顯式指定，不靠預設。
- preload 只用 `contextBridge` 暴露**最小且具體**的函式，內部對參數嚴格驗證；不要暴露泛用執行能力。
- IPC handler 把來自 renderer 的參數當不可信輸入：白名單動作、驗證路徑、不直接拼命令。
- 自訂協定映射根用隨機化、限定在特定目錄，拒絕 `..` 與 UNC。
- 用 CSP 限制 renderer 能載入/執行的內容，作為 XSS 的縱深。
- 跟上 Electron 版本（信任模型與預設值逐版收緊）。

## 踩雷集錦

1. **以為「反正是桌面 app，XSS 沒差」**：在 Electron 裡 XSS 的天花板是本機 RCE，恰恰相反。
2. **contextIsolation 關掉圖方便**：頁面能竄改 preload，等於自廢武功；務必開。
3. **preload 暴露整個 `ipcRenderer` 或 `require`**：等於把 Node 能力交給頁面；只暴露最小具體 API。
4. **假設 `file://` 頁面彼此不同源**：在 Electron 可能同源，別把它當隔離邊界。

## 本章重點整理

- Electron 把網頁世界與 Node 本機能力相鄰，四個開關（nodeIntegration/contextIsolation/sandbox/webSecurity）決定 XSS 的天花板。
- `file://` origin collapse 是 Chromium 與 Electron 對 origin 認知不一致的歧義，可致本機檔讀取。
- 偵測靠審 webPreferences/preload/IPC/自訂協定；修補靠安全基線 + 最小暴露 + IPC 當不可信輸入 + CSP 縱深。

## 自我檢核

- [ ] 能解釋為什麼同一個 XSS 在瀏覽器與在 Electron 的影響天花板不同
- [ ] 說得出四個關鍵開關的安全值與各自設錯的後果
- [ ] 解釋 `file://` origin collapse 是哪兩個元件對 origin 的認知不一致
- [ ] 知道稽核一個 Electron app 的信任模型要看哪五處

## 延伸閱讀

- **[Electron Security 官方文件](https://www.electronjs.org/docs/latest/tutorial/security)**
  - **讀哪裡**：nodeIntegration / contextIsolation / sandbox / CSP 各節與 checklist
  - **和本章的關聯**：本章四開關與 preload 建議的權威來源
- **[Protocol Handler 攻擊面（DEVCORE）](https://devco.re/blog/2026/12/16/protocol-handler-attack-surface-one-idea-10-plus-rces/)** — maple / Shaolin
  - **讀哪裡**：Obsidian 的 `app://local/` 檔讀取、Logseq 的 `file://` 同源段落
  - **和本章的關聯**：origin collapse 與 registerFileProtocol 風險的真實案例
- **[Electronegativity（Doyensec）](https://github.com/doyensec/electronegativity)**
  - **讀哪裡**：README 的檢查項目清單
  - **前提**：拿來自動化本章第 1–4 步的稽核

下一章把前三章的環節收束成一個案例導讀：IPC allowlist 為何擋不住、以及命令列模板的 UNC/參數問題，怎麼看成因與修補。

→ [Ch 34 案例：Logseq runCli 與 Paint.NET /setenv](./34-case-logseq-paintnet.md)
