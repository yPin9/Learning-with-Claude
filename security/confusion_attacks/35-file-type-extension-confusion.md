# Ch 35 — 檔案類型與副檔名混淆（polyglot）

> **目標**：理解「同一個位元組串，副檔名、magic byte、內容嗅探（content sniffing）、解析器各自認為它是什麼檔」這種多方認知不一致怎麼被利用，以及怎麼在上傳、儲存、提供三端用一致的型別判定把它收緊。

> **本章定位**：機制 + 偵測/修補。本章材料較通用，照一般深度寫；涉及具體繞過時給偵測樣態與修補，不給可運作攻擊。

## 為什麼需要這個？

「這是什麼檔」看似簡單，實際上系統裡至少有四個元件各有一套答案：

- **副檔名**：`.jpg` → 大家叫它圖片。
- **Magic byte**：檔頭幾個位元組（`FF D8 FF` = JPEG、`PK` = zip）。
- **內容嗅探**：瀏覽器/框架掃內容猜型別（MIME sniffing）。
- **實際解析器**：真正打開它的程式（圖片庫、zip 解壓、PHP 直譯器）。

只要其中兩個答案不同，就有混淆空間。**Polyglot**（多型檔）就是刻意構造「同時是合法 A 檔、也是合法 B 檔」的位元組串，讓不同元件各取所需。

## 先建立直覺

```text
   同一份 bytes：
   ┌───────────────────────────────┐
   │ GIF89a...<?php ... ?>          │
   └───────────────────────────────┘
      │               │
   圖片庫看前幾 byte：  PHP 直譯器掃到 <?php：
   「合法 GIF」          「有 PHP 可執行」
      │               │
   上傳檢查放行(是圖片)  伺服器當 PHP 執行 → 影響
```

上傳端的「型別檢查」和提供端的「如何處理」對同一份檔案給了不同答案。這是 [Ch 1](./01-confusion-overview.md) 分類裡「編碼/型別歧義」的檔案版。

## 核心機制：三種常見錯位

1. **副檔名 vs 內容**：只靠副檔名判型（`.jpg` 就當圖），但儲存/提供時又依內容或另一個副檔名處理。經典的「圖片裡藏腳本、用某種路徑讓它被當腳本執行」屬此類。
2. **Magic byte 寬鬆 vs 解析器寬鬆**：很多格式容許前面有垃圾或後面有附加資料（zip 的目錄在檔尾、GIF 容許註解），於是能把另一種格式塞進同一檔。
3. **內容嗅探 vs 宣告型別**：瀏覽器在某些情況忽略 `Content-Type` 而自行嗅探，把本該當下載的檔當 HTML 解析 → 儲存型 XSS。

> 影響等級：從**儲存型 XSS**（嗅探把上傳檔當 HTML）、**繞過上傳過濾**，到特定情境的**RCE**（上傳檔被當可執行腳本）。

## 怎麼偵測

1. **上傳管線稽核**：型別判定是只看副檔名、只看 Content-Type、還是看 magic byte？三者是否交叉驗證？單一依據就是紅旗。
2. **polyglot 掃描**：對上傳檔檢查「是否同時符合多種格式特徵」（例如既有圖片 magic、又含 `<?php`/`<script`/`<!DOCTYPE html`）。這可做成上傳時的偵測規則。
3. **提供端檢查**：靜態檔是否以 `Content-Type` + `X-Content-Type-Options: nosniff` 提供？使用者上傳內容是否從獨立網域/路徑提供、是否強制 `Content-Disposition: attachment`？
4. **解析器盤點**：上傳目錄下的檔案可能被哪些解析器碰到（PHP？圖片庫？壓縮？），各自對「這是什麼」的判定是否一致。

### 實際偵測：polyglot 掃描器

第 2 點可以做成可跑的上傳時偵測：檢查一份 bytes 是否**同時**帶圖片 magic（檔頭）與可執行/標記內容（`<?php`、`<script`、`<!DOCTYPE html`…）。兩者並存就是 polyglot 體質：

```python
#!/usr/bin/env python3
"""polyglot_scan.py — 偵測同時符合多種格式特徵的檔案。純讀位元組，不執行。"""
import sys
IMG_MAGIC = {b"\xff\xd8\xff":"JPEG", b"GIF87a":"GIF", b"GIF89a":"GIF",
             b"\x89PNG\r\n\x1a\n":"PNG", b"PK\x03\x04":"ZIP/OOXML"}
ACTIVE = [b"<?php", b"<?=", b"<script", b"<!DOCTYPE html", b"<html", b"#!/"]
def scan(data: bytes):
    img = [name for magic, name in IMG_MAGIC.items() if data.startswith(magic)]
    active = sorted({t.decode('latin1') for t in ACTIVE if t.lower() in data.lower()})
    return img, active, bool(img and active)
def main(argv):
    rc = 0
    for path in argv[1:]:
        img, active, poly = scan(open(path, "rb").read())
        verdict = "POLYGLOT (reject)" if poly else "ok"
        print(f"{path}: img_magic={img or '-'} active_markers={active or '-'} => {verdict}")
        if poly: rc = 1
    return rc
if __name__ == "__main__":
    sys.exit(main(sys.argv))
```

餵一個 GIF 檔頭後藏 `<?php` 的檔、一個乾淨 PNG、一個純 HTML 頁，**實際輸出**：

```text
evil.gif: img_magic=['GIF'] active_markers=['<?php'] => POLYGLOT (reject)
clean.png: img_magic=['PNG'] active_markers=- => ok
page.html: img_magic=- active_markers=['<!DOCTYPE html', '<html'] => ok
```

三行各有教學點：`evil.gif` 圖片 magic 與 `<?php` 並存 → 判 polyglot 擋下；`clean.png` 只有圖片特徵 → 放行；`page.html` **只有** HTML 標記、沒有圖片 magic → 它不是 polyglot（判 `ok`），但它確實是「會被嗅探成 HTML」的內容——這提醒你：**polyglot 掃描擋的是「偽裝成圖片的夾帶」，「純 HTML 被當頁面執行」要靠提供端的 `nosniff` + 獨立來源（本章第 3 點），兩道管的是不同問題**。這支掃描器是粗篩第一道；真正根治仍是「重新編碼」（見下節），把夾帶內容在解碼重輸出時丟掉。

## 怎麼修

- **型別判定單一權威、交叉驗證**：以 magic byte/可信的內容嗅探為準，且**重新編碼**（例如把上傳圖片用圖片庫解碼後再重新輸出），讓夾帶的其他格式內容在重新編碼時被丟棄。
- **儲存與副檔名正規化**：伺服器端重新命名、用白名單副檔名、不信任使用者提供的檔名/副檔名。
- **提供端**：使用者內容放獨立來源（cookieless 網域）、一律 `nosniff`、下載類強制 `attachment`，不讓它被當 HTML 嗅探。
- **不要讓上傳目錄可執行**：關掉該目錄的腳本處理（對應 [Ch 13/14](./13-documentroot-confusion.md) 的 handler 設定）。
- **縱深**：CSP 降低儲存型 XSS 影響。

## 對比與取捨

| 判型依據 | 可靠度 | 問題 |
|---|---|---|
| 只看副檔名 | 低 | 最易被騙 |
| 只看 Content-Type（使用者給） | 低 | 使用者可控 |
| Magic byte | 中 | 寬鬆格式仍可 polyglot |
| Magic byte + 重新編碼 | 高 | 需要能解碼/重編的格式支援 |

最強的單一招是**重新編碼**：把檔案用權威解析器讀進來、再輸出乾淨版本，夾帶內容自然消失。

## 踩雷集錦

1. **只用副檔名或只信 Content-Type 判型**：兩者都使用者可控，是最常見的上傳繞過根因。
2. **以為「magic byte 對了就安全」**：寬鬆格式容許夾帶，magic 對不代表沒夾帶其他格式。
3. **把使用者上傳內容和主站同源提供**：嗅探把它當 HTML 就是儲存型 XSS；要獨立來源 + nosniff。
4. **上傳目錄還開著腳本處理**：圖片裡的腳本被當程式執行的前提，往往是目錄設定沒關執行。

## 進階：再往深一層

Polyglot 的理論邊界很有意思——有些格式對（PDF/ZIP、GIF/JS、JPEG/PHP）特別容易共存，因為一個看檔頭、一個看檔尾、一個容許註解區。想深入可研究「格式的解析起點與容錯區在哪」，這決定了兩種格式能不能無衝突疊合。防守上這也提醒你：**交叉驗證要涵蓋檔頭與檔尾、以及格式允許的「自由區」**，不是看前幾個 byte 就算數。

## 本章重點整理

- 副檔名、magic byte、內容嗅探、實際解析器對「這是什麼檔」常給不同答案，polyglot 刻意利用之。
- 影響從儲存型 XSS、上傳過濾繞過到 RCE。
- 修補核心：單一權威判型 + 重新編碼 + 獨立來源提供 + nosniff + 上傳目錄不可執行 + CSP 縱深。

## 自我檢核

- [ ] 能列出對「這是什麼檔」會給出不同答案的至少三個元件
- [ ] 解釋為什麼「重新編碼」是比「檢查 magic byte」更強的防禦
- [ ] 說得出提供使用者上傳內容時的三個必要設定（獨立來源、nosniff、attachment）
- [ ] 知道為何「看前幾個 byte」不足以判斷有沒有 polyglot 夾帶

## 延伸閱讀

- **[WHATWG — MIME Sniffing Standard](https://mimesniff.spec.whatwg.org/)**
  - **讀哪裡**：瀏覽器何時會忽略宣告型別而自行嗅探；`nosniff` 的效果
  - **和本章的關聯**：解釋嗅探 vs 宣告型別分歧的權威規則
- **[OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)**
  - **讀哪裡**：型別驗證、重新命名、重新編碼、獨立來源提供各節
  - **和本章的關聯**：本章修補建議的對應實務清單
- **[Ange Albertini — Corkami（檔案格式與 polyglot 圖解）](https://github.com/corkami/pics)**
  - **讀哪裡**：各格式的結構圖與 polyglot 範例圖
  - **前提**：想理解「為什麼某兩種格式能疊在一起」時對照看，能建立很強的視覺直覺

Part 6 到此。桌面與 OS 層的歧義，和前面 Web、編碼層的歧義，骨架完全一樣：兩個元件對同一份輸入各有解讀。最後一個 Part 把全課的偵測能力系統化，做成可放進 CI 的工具與方法。

→ [Ch 36 系統化找 confusion：差分測試的工程做法](./36-systematic-differential-testing.md)
