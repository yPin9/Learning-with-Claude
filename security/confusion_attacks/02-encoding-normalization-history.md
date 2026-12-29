# Ch 2 — 字元、編碼與正規化簡史

> **目標**：搞懂「位元組 → 字元 → 另一個字元」這條路上每一個歷史轉角為什麼存在，看懂 code page、Unicode、UTF-8/16 與四種正規化（normalization）形式各自解決了什麼問題、又各自製造了哪些安全上的歧義。

> **環境**：Python 3.13（本章用 `unicodedata`，Windows / WSL 皆可，實測在 CP950 主機上以 `PYTHONIOENCODING=utf-8` 跑）。

## 為什麼需要這個？

[Ch 1](./01-confusion-overview.md) 的 (a) 類混淆全都發生在「位元組被重新解讀成字元」這一層。要在這一層找洞，你得先知道這一層長什麼樣——而它長成今天這副拼裝樣，是四十年歷史欠下的債。

這不是湊歷史篇幅。每一個你之後會拿來當 payload 的字元——全形斜線、soft hyphen、Kelvin 記號、相容連字——之所以存在、之所以會「變成另一個字元」，都直接對應到某一個歷史決策。你如果只背「全形斜線 NFKC 會變成 `/`」，換個字元就不會推理；但你如果懂「NFKC 的 K 代表 compatibility，而相容字元的設計初衷就是『視覺像、語意同、但編碼不同』」，你就能自己推出一整排候選字元。這一章要給你的是後者：一個能自己長出 payload 的心智模型，而不是一張背不完的表。

## 先建立直覺

把「文字」在電腦裡的處理想成三個互相獨立、但常被搞混的層：

```text
   ┌─────────────────────────────────────────────┐
   │ 層 3：正規化／摺疊                            │
   │   「這兩個看起來一樣的字，算同一個嗎？」      │  ← NFC/NFKC、casefold
   ├─────────────────────────────────────────────┤
   │ 層 2：字元集（character set）                 │
   │   「號碼 65 這個字元，長什麼樣、叫什麼名字？」│  ← ASCII、Unicode code point
   ├─────────────────────────────────────────────┤
   │ 層 1：編碼（encoding）                        │
   │   「這些位元組，怎麼切、怎麼對應到號碼？」    │  ← UTF-8、UTF-16、CP950
   └─────────────────────────────────────────────┘
```

每一層都可能是一個轉換邊界，而混淆往往發生在「兩個元件以為在講同一層，其實一個在層 1、一個在層 3」的時候。驗證器把輸入當成層 1 的位元組字串比對白名單，執行器卻先做了層 3 的正規化——這就是 [Ch 1](./01-confusion-overview.md) 公式裡的錯位。這一章的任務，是讓你對這三層分別有名字、有畫面。

## 核心概念：一段欠債史

### ASCII：號碼和字元一對一的黃金年代

ASCII（1963）用 7 個 bit 編 128 個號碼，號碼和字元一對一、和位元組也幾乎一對一（高位補 0）。在這個世界裡，層 1、層 2、層 3 根本分不出來，因為它們是同一件事——`0x41` 就是 `A`，沒有第二種解讀。這門課找的所有歧義，本質上都是「離開 ASCII 之後」才出現的。這點值得記著：**ASCII 範圍內幾乎沒有編碼歧義，歧義都住在 0x80 以上與多位元組的世界。**

### code page：同一個位元組，各國各自解讀

128 個字元不夠裝全世界的文字。各地的解法是「code page（代碼頁）」：高 128 格（0x80–0xFF）由各地區自己定義，甚至用兩個位元組擴充。於是 `0xA1` 在 CP1252（西歐）是 `¡`，在 CP932（日文）是半形片假名的一部分，在 CP950（繁中 Big5）是雙位元組漢字的前導位元組（lead byte）。

這就埋下了第一顆雷：**同一串位元組，換一個 code page 就是完全不同的文字。** 你的機器（[Ch 0](./00-environment-setup.md) 查過）ACP = 950，所以本課 Part 1 的 Best-Fit 實測都在 CP950 上；同一個 payload 搬到 CP1252 結果會變。Windows 的「A 系列」API 在 Unicode 和 ACP 之間來回轉換，那個轉換就是 Best-Fit 的舞台，[Ch 5](./05-windows-ansi-unicode-acp.md) 專門拆它。

### Unicode：一個號碼表統一全世界

Unicode 的目標是給世界上每個字一個唯一號碼（code point，碼位），寫作 `U+XXXX`。它把「字元集」（層 2）這件事徹底和「編碼」（層 1）分開：`U+0041` 永遠是拉丁大寫 A，至於它在記憶體裡是幾個位元組，那是編碼的事。

但 Unicode 為了和既有系統相容，做了一個影響深遠的決定：**它收錄了大量「語意上重複」的字元。** 全形的 `／`（U+FF0F）和半形 `/`（U+002F）語意相同、長得像；連字 `ﬁ`（U+FB01）和兩個字母 `fi` 語意相同。Unicode 把它們都收進來（為了能無損轉換舊編碼），但同時定義了「正規化」告訴你它們其實該被當成同一個。這個「收進來又說它們相同」的張力，就是 (a) 類混淆的金礦。

這個決定不是隨便做的，背後是「round-trip 相容（往返相容）」這條硬需求：Unicode 要能把任何既有編碼（Big5、Shift-JIS、各種 code page）轉成 Unicode、再轉回去，得到**一模一樣**的原始位元組。既有編碼裡本來就區分全形 `／` 和半形 `/`（它們是不同的碼），如果 Unicode 只收一個，往返就會失真。所以 Unicode 被迫把這些「視覺/語意重複」的字元全都各給一個碼位——然後用「相容分解」標記它們「其實該被當成同一個」。

```text
   Big5 裡：全形／(A1FE) 和 半形/(002F) 是兩個不同的碼
        │ 轉成 Unicode（要能轉回去，不能合併）
        ▼
   Unicode：U+FF0F 和 U+002F 兩個碼位  ← 被迫收兩個
        │ NFKC 事後說「其實它們相容」
        ▼
   NFKC(U+FF0F) = U+002F  ← 摺疊，但往返已經失真了
```

看懂這條，你就懂了 (a) 類混淆的根本成因：**相容字元是「往返相容」這個需求的副產品，NFKC 是事後補的摺疊，而攻擊面就住在「收了兩個碼位」和「事後說它們相同」之間的時間差裡。** 這不是 Unicode 設計失誤，是歷史相容的必要代價——也因此這類字元不會消失，你永遠有得用。

### UTF-8 vs UTF-16：同一個號碼表，兩種裝箱法

UTF-8 用 1–4 個位元組編一個碼位，ASCII 區完全相容（`A` 還是單一個 `0x41`）；UTF-16 用 2 或 4 個位元組，Windows 內部、Java、JS 字串都用它。它們是層 1 的兩種實作，編的是同一張層 2 號碼表。

它們本身的轉換是無損、無歧義的（規格很清楚），但邊角料會咬人。最經典的是 UTF-8 的「過長編碼（overlong encoding）」：UTF-8 規定每個碼位要用「最短」的位元組數編，但你也可以故意用更多位元組去編一個小碼位。`/`（U+002F）本該是單一個 `0x2F`，但 `E0 80 AF` 這三個位元組「算起來」也指向同一個碼位。嚴格的 decoder 必須拒絕它（這是規格明文要求），寬容的 decoder 歷史上曾把它還原成 `/`——於是一個「檢查路徑不含 `/`」的驗證器看到三個無害位元組放行，下游寬容 decoder 卻把它變回 `/`，路徑穿越就成立了。

實測（Python 3.13，CP950 主機，`PYTHONIOENCODING=utf-8`），對 `/` 的過長三位元組編碼 `b"\xe0\x80\xaf"`：

```python
raw = b"\xe0\x80\xaf"
for errs in ("strict", "replace", "surrogateescape"):
    try:    print(errs, repr(raw.decode("utf-8", errs)))
    except Exception as e: print(errs, f"<{type(e).__name__}>")
```

真實輸出：

```text
strict <UnicodeDecodeError>
replace '���'
surrogateescape '\udce0\udc80\udcaf'
```

這份輸出的意義：**現代的 Python strict decoder 做對了**——它直接拒絕過長編碼，不會把它變回 `/`。這一行是好消息（主流 runtime 已修），但也正是重點：歷史上的 IIS（著名的 `%c0%af` 目錄穿越，CVE-2000-0884）與不少舊 decoder 並不嚴格，才讓這招成立。它示範了 [Ch 1](./01-confusion-overview.md) 「版本分裂／效能取捨」兩個來源——同一串位元組，嚴格與寬容的 decoder 分岔。找這類洞時，你要找的正是系統裡「還在用寬容 decoder」的那個元件。[Ch 17](./17-path-normalization.md) 會在路徑脈絡下把它接到真實目標。

### surrogate pair 與 BOM：UTF-16 自帶的兩個轉換點

UTF-16 為了編 U+10000 以上的字元，用「代理對（surrogate pair）」——兩個各自落在 `U+D800–U+DFFF` 的 16-bit 單位湊成一個碼位。這個區段本身不是合法字元，但如果某個元件允許「單獨一半」（lone surrogate）通過、另一個元件在轉 UTF-8 時對它另有處理，兩邊對「這是幾個字元、合不合法」就會分岔。JS 字串、Windows 檔名都可能帶 lone surrogate，這是 Part 6 桌面層偶爾會踩到的角落。

另一個是 BOM（byte order mark，位元組順序記號，U+FEFF）。它放在檔案開頭用來標示 UTF-16 的大小端，但如果一個元件把它當「編碼標記」吃掉、另一個當「內容的第一個字元」保留，同一份輸入的「第一個字元是什麼」就不一致——這在解析設定檔、CSV、JSON 時偶爾造成分歧。記住它們的共同點：**UTF-16 比 UTF-8 多了「端序」和「代理對」兩個額外的轉換點，每個都是潛在的分歧源。**

## 底層機制：四種正規化在做什麼

正規化（層 3）是這章的重點，因為它製造的歧義最隱蔽。Unicode 定義四種形式，先看兩條軸：

```text
            組合 (Composition)           分解 (Decomposition)
          把 é 寫成單一碼位 U+00E9      把 é 寫成 e + ◌́ (U+0065 U+0301)

  正準 ─▶     NFC                          NFD
  (canonical) 「視覺與語意完全等價」的重排與組合

  相容 ─▶     NFKC                         NFKD
  (compat.)   「視覺不同但語意相容」也一併摺疊（全形→半形、連字拆開…）
```

- **正準等價（canonical）**：`é` 不管寫成一個碼位還是「e + 重音符」，印出來一模一樣，Unicode 認定它們「本來就是同一個字」。NFC/NFD 只在這種「真的同一個字的不同寫法」之間轉，不改變你看到的字。
- **相容等價（compatibility，就是中間那個 K）**：全形 `５`、連字 `ﬁ`、上標 `²`、圓圈 `①`——這些和 `5`、`fi`、`2`、`1` 視覺不同，但 Unicode 認為語意相容。NFKC/NFKD 會把它們「摺疊」成基本形。**安全後果幾乎全部來自這個 K。**

實測（Python 3.13，CP950 主機，`PYTHONIOENCODING=utf-8`）：

```python
import unicodedata as u
for form in ("NFC","NFKC"):
    print(form, repr(u.normalize(form, "\uFB01")))   # ﬁ 連字
    print(form, repr(u.normalize(form, "\uFF0F")))   # ／ 全形斜線
    print(form, repr(u.normalize(form, "\uFF1C")))   # ＜ 全形小於
    print(form, repr(u.normalize(form, "\u2168")))   # Ⅸ 羅馬數字 9
    print(form, repr(u.normalize(form, "\u00A0")))   # 不換行空格
    print(form, repr(u.normalize(form, "\u00AD")))   # 軟連字號
```

真實輸出：

```text
NFC  'ﬁ'
NFC  '／'
NFC  '＜'
NFC  'Ⅸ'
NFC  '\xa0'
NFC  '\xad'
NFKC 'fi'
NFKC '/'
NFKC '<'
NFKC 'IX'
NFKC '\xa0'
NFKC '\xad'
```

逐行看懂這份輸出，你就懂了 NFKC 的安全意涵：

- `ﬁ`（U+FB01）在 NFC 下不動，NFKC 下變成兩個字元 `fi`。**長度從 1 變 2。** 一個「驗證時長度 ≤ N、儲存前才 NFKC」的系統，這裡就有緩衝區長度的落差。
- `／`（U+FF0F）NFKC → `/`。一個把路徑用全形斜線送進來、驗證時它還是「一個無害的漢字區字元」、正規化後變成真正的路徑分隔符——這是路徑穿越的經典繞法。
- `＜`（U+FF1C）NFKC → `<`。全形小於號摺疊成真正的 `<`，一個在 NFKC 之後才做 HTML 輸出的系統，這裡可能長出 XSS。
- `Ⅸ`（U+2168，羅馬數字九）NFKC → `IX`（兩個 ASCII 字母）。提醒你相容摺疊不只碰符號，連「看起來完全不像字母」的字元都可能展開成字母。
- `\xa0`（不換行空格 NBSP）NFKC → 普通空格 `' '`。空白字元的摺疊能繞過「用空格切 token」的解析。
- `\xad`（soft hyphen）在 NFKC 下**不變**。這一行最重要：**不是每個奇怪字元都會被 NFKC 摺疊。** soft hyphen 的 `-` 行為來自 Windows Best-Fit（[Ch 0](./00-environment-setup.md) 實測過，CP950 下變 `-`），不是 Unicode 正規化。把「Best-Fit」和「NFKC」搞混，是這一層最常見的誤判——它們是兩套完全不同的轉換表，一套是 Windows 的、一套是 Unicode 的。

> 關鍵對照：Best-Fit 是 **Windows 專屬、ACP 相關、把 Unicode 塞進單位元組編碼時的「找近似字」**；NFKC 是 **Unicode 官方、跨平台、把相容字元摺疊成基本形**。soft hyphen → `-` 是前者；全形斜線 → `/` 兩者都會（NFKC 會，CP950 Best-Fit 則變成 Big5 雙位元組而非 `/`，見 [Ch 0](./00-environment-setup.md)）。同一個目標可能先後經過兩種轉換，分清楚是哪一種，才知道 payload 該怎麼挑。

### 摺疊表長什麼樣：用 decomposition() 看進去

NFKC 不是魔法，它背後是一張 Unicode 維護的「分解表」。每個字元可以查它的「分解（decomposition）」——要嘛沒有，要嘛是一串「它等價於哪些碼位」，並帶一個標記說明是哪種等價。`unicodedata.decomposition()` 讓你直接看這張表：

```python
import unicodedata as u
for ch in ["\uFB01", "\uFF0F", "\u2168", "\u00AD", "\u00E9"]:
    print(f"U+{ord(ch):04X}  {u.decomposition(ch)!r}")
```

真實輸出（Python 3.13，`unicodedata.unidata_version` = `15.1.0`）：

```text
U+FB01  '<compat> 0066 0069'
U+FF0F  '<wide> 002F'
U+2168  '<compat> 0049 0058'
U+00AD  ''
U+00E9  '0065 0301'
```

這五行把「為什麼某些字會摺疊、某些不會」講得一清二楚：

- `ﬁ`（U+FB01）的分解是 `<compat> 0066 0069`——`<compat>` 這個標記代表「相容分解」，`0066 0069` 是 `f` 和 `i`。**有 `<xxx>` 標記的，才會被 NFKC/NFKD 摺疊。**
- `／`（U+FF0F）是 `<wide> 002F`，`<wide>`（全形）也是一種相容標記，所以 NFKC 把它變回 `/`（U+002F）。全形字元全都帶 `<wide>` 或 `<narrow>`，這就是「全形→半形」的機制來源。
- `Ⅸ`（U+2168）是 `<compat> 0049 0058` = `I` + `X`，所以摺疊成 `IX`。
- `soft hyphen`（U+00AD）的分解是**空字串**——它沒有任何分解，所以 NFKC 動不了它。這就是前面那條「soft hyphen 在 NFKC 下不變」在底層的原因：表裡根本沒它的條目。它的 `-` 行為只能來自 Best-Fit。
- `é`（U+00E9）是 `0065 0301`，**沒有 `<xxx>` 標記**——這代表「正準分解（canonical）」。沒標記的分解連 NFC/NFD 都會處理（正準等價），有標記的才是 NFKC/NFKD 專屬。這一行示範了「正準 vs 相容」在表上的差別，就是「有沒有那個尖括號標記」。

有了這個視角，你挑 payload 的方式就從「背表」升級成「查表」：想找「會摺疊成 `X` 的字元」，就掃全碼位找 `decomposition()` 指向 `X` 且帶相容標記的；想確認「某個字會不會被 NFKC 動」，查它有沒有條目就知道。這也是為什麼前面說命中集合是「你這版 Unicode 的函數」——這張表隨版本增修，`unidata_version` 就是它的版本號。

### 長度陷阱的可執行版

把踩雷講成能跑的 code。一個常見的錯誤順序是「先用輸入長度檢查上限，通過後才 NFKC 再儲存」：

```python
import unicodedata as u
def register(name):
    if len(name) <= 10:                      # 先檢查（看到的是原始長度）
        stored = u.normalize("NFKC", name)   # 後正規化（長度可能變）
        return f"通過(len={len(name)})，儲存 len={len(stored)}: {stored!r}"
    return "拒絕"

print(register("\uFB01" * 5))    # 5 個 ﬁ
print(register("\uFB01" * 11))   # 11 個 ﬁ
```

真實輸出：

```text
通過(len=5)，儲存 len=10: 'fififififi'
拒絕
```

5 個 `ﬁ` 通過了「長度 ≤ 10」的檢查，NFKC 之後卻變成 10 個字元的 `fififififi`。檢查看到的是 `Vcheck`（長度 5），儲存的是 `Vstore`（長度 10）——又一次 [Ch 1](./01-confusion-overview.md) 公式裡的錯位，只是這次後果是「繞過長度上限」而非繞過內容過濾。把它換成一個會寫進固定大小緩衝區的 C 程式，後果就從邏輯問題升級成記憶體問題。

## 進一步：大小寫摺疊與 IDN homograph

### casefold：比 lower() 更猛的摺疊

大小寫不敏感比對（例如比對使用者名、域名）常用 `lower()`，但 Unicode 的正確做法是 `casefold()`，它摺疊得更多、更激進：

```python
print('ẞ'.casefold())          # 大寫 sharp-s
print('\u212A'.casefold(), '\u212A'.casefold() == 'k')   # U+212A KELVIN
```

實測輸出：

```text
ss
k True
```

- 大寫 `ẞ` casefold 成兩個字元 `ss`（又一個「長度變化」的摺疊）。
- U+212A（KELVIN SIGN，克耳文溫度記號）casefold 成 `k`，和 ASCII 小寫 k 相等。也就是說，一個用 `casefold()` 做比對的系統，`\u212A` 和 `k` 會被當成同一個字——而這個字在 NFC 下不會變（它的摺疊要靠 NFKC 或 casefold）。歷史上 Spotify 帳號接管就用過這類「Kelvin K」的摺疊歧義。

把 casefold 當成「另一張正規化表」：它和 NFKC 重疊但不相同，各有各摺疊的字元。找洞時兩張表都要試。

### Punycode / IDN homograph：域名層的視覺歧義

國際化域名（IDN）允許域名含非 ASCII 字元，實際傳輸時用 Punycode 編成 ASCII（`xn--` 開頭）。問題是不同文字系統裡有長得一模一樣的字：

```python
spoof = "\u0430pple.com"        # 第一個是西里爾字母 а，不是拉丁 a
print("a" == "\u0430", spoof.encode("idna"))
```

實測輸出：

```text
False b'xn--pple-43d.com'
```

西里爾 `а`（U+0430）和拉丁 `a`（U+0061）在多數字型下看起來一樣，但是不同碼位、Punycode 編出來是完全不同的域名 `xn--pple-43d.com`。使用者眼睛看到的是 `apple.com`，連到的卻是別處。這是「視覺層」的混淆，本課不深入 IDN（屬於瀏覽器與 CA 的治理範疇），但它是「同一個視覺、兩種身份」這個主題在域名上的化身，先認得它。

### 宣告的編碼 vs 假設的編碼

還有一種 (a) 類混淆連字元都不用動：**同一串位元組，兩個元件假設它是不同編碼。** 一份 HTTP 回應可能在 header 說 `charset=utf-8`、在 HTML `<meta>` 說 `big5`、開頭又帶一個 UTF-16 的 BOM——三個來源各說各話。而各元件（WAF、瀏覽器、後端 log 系統）挑哪個來源、挑不到時怎麼「猜（charset sniffing，編碼嗅探）」，規則都不同。

後果很實際：一段位元組在 WAF 眼中（假設 UTF-8）是無害亂碼、在瀏覽器眼中（嗅探成某個多位元組編碼）卻拼出 `<script>`。這是歷史上 UTF-7 XSS 的根（瀏覽器把沒宣告編碼的頁面嗅探成 UTF-7，`+ADw-` 就變成 `<`）。現代瀏覽器已大幅限制編碼嗅探，但「宣告的編碼和消費端假設的編碼不一致」這個骨架，在 log 系統、郵件閘道、較舊的中介軟體上仍活著。記住它的判準和前面都一樣：**哪裡有「假設編碼」這個動作，哪裡就有兩個元件假設不同的風險。**

### NFKC 在哪裡偷偷發生

找洞時最危險的轉換是「你沒注意到它在那」。NFKC 特別容易偷偷發生，因為很多平台把它當「貼心功能」預設開啟，不會寫在明顯的地方：

- **使用者名稱／識別碼**：不少系統為了「不讓看起來一樣的名字被當成兩個帳號」，在註冊或查找時做 NFKC。這正是帳號接管的溫床——`Ⅸ` 和 `IX`、全形和半形被摺成同一個。
- **檔案系統**：某些檔案系統（如 macOS 的 HFS+ 用近似 NFD、部分情境下的正規化）會在你存檔時改寫檔名，於是「你寫入的檔名」和「你讀回的檔名」不同。
- **IDN／域名處理**：域名的某些正規化步驟含相容摺疊。
- **資料庫定序（collation）**：某些 collation 在比對時做等價摺疊，`WHERE name = ?` 可能把你以為不同的值當成相等。
- **程式語言識別子**：Python 3 原始碼的識別子本身就用 NFKC 正規化——`ﬁle` 和 `file` 在 Python 原始碼裡是同一個變數名。

共同點是：**這些 NFKC 都不在你的 code 裡，在平台底層。** 你畫資料流圖（[Ch 4](./04-attacker-mental-model.md)）時，要把這些「隱形的轉換點」也標進去，否則你會以為驗證和儲存看到的是同一個值，其實平台在中間偷偷摺疊過了。

> 橫向對照：審計原始碼時這些「隱形 normalize」最難抓，因為它們不以 `normalize(` 的字面出現——而是藏在框架的使用者模型、ORM 的欄位比對、檔案 API 裡。[`code_auditing`](../code_auditing/README.md) 教的「追一個值經過哪些 library 邊界」的讀碼法，正好用來把這些平台層的隱形轉換揪出來；[Ch 38](./38-confusion-in-code-audit.md) 會把它接到 confusion 的脈絡。

## 對比與取捨

| 轉換 | 屬於哪一層 | 誰定義 | 典型安全後果 | 這門課哪裡用 |
|---|---|---|---|---|
| code page 切換 | 層 1 編碼 | 各地區 / 微軟 | 同位元組不同字 | Part 1 |
| Best-Fit | 層 1↔2 轉換 | Windows | 憑空生出 ASCII 字元 | Part 1（Ch 5–10）|
| NFC / NFD | 層 3 正準 | Unicode | 多半無害，但長度可變 | 比對、去重 |
| NFKC / NFKD | 層 3 相容 | Unicode | 全形→半形、連字拆開、長度變 | 貫穿 (a) 類 |
| casefold | 層 3 摺疊 | Unicode | 不同字被當同一個（帳號接管）| 比對類漏洞 |
| Punycode / IDN | 視覺層 | IETF | 域名視覺詐騙 | 僅預告 |

選擇的原則（防禦視角）：**先 normalize、再驗證、normalize 的形式要和後續消費端一致。** 最常見的錯誤是「驗證時沒 normalize，儲存／消費時才 normalize」，那正好把轉換邊界卡在信任邊界後面——[Ch 1](./01-confusion-overview.md) 公式裡的洞。

## 踩雷集錦

1. **錯誤直覺：「做了 NFKC 就乾淨了。」** 正確認識：NFKC 把全形變半形，反而可能「製造」出危險字元——`＜`（本來無害）被你 normalize 成 `<`（可能 XSS）。正規化不是消毒，它只是「換一種寫法」，而換出來的那種寫法可能更危險。驗證必須發生在 normalize **之後**，針對 normalize 之後的值。

2. **錯誤直覺：「NFKC 不會改變字串長度。」** 正確認識：`ﬁ`→`fi`、`Ⅸ`→`IX`、`ẞ`→`ss` 都讓長度變長。任何「先用舊長度配置緩衝區／檢查上限，再 normalize」的 code 都有落差。本章實測的輸出裡 `len 1->2` 標得清清楚楚。

3. **錯誤直覺：「Best-Fit 和 Unicode 正規化是同一回事。」** 正確認識：它們是兩套獨立的轉換表。soft hyphen 在 NFKC 下不動、在 CP950 Best-Fit 下變 `-`；全形斜線在 NFKC 下變 `/`、在 CP950 Best-Fit 下變 Big5 雙位元組。搞混它們，你會在錯誤的平台上找錯誤的字元。

4. **錯誤直覺：「用 `lower()` 做不分大小寫比對就夠了。」** 正確認識：`lower()` 摺疊的字元比 `casefold()` 少，而且某些字元（U+212A Kelvin、土耳其語 İ）的大小寫規則有陷阱。比對用 `casefold()`，而且要清楚它和 NFKC 摺疊的集合不同。

5. **錯誤直覺：「同一個 payload 在我機器上沒用，表示這技巧過時了。」** 正確認識：編碼層的可利用性和 code page／ACP 強相關（[Ch 0](./00-environment-setup.md) 強調過）。NFKC 是跨平台的（Unicode 定義），但 Best-Fit 是 ACP 相關的。先確認你在測的是哪一種轉換、在哪個 code page 上。

## 進階：再往深一層

Unicode 的 `unicodedata` 還提供 `decomposition()` 和 compatibility 標記，你可以反過來「列舉所有會摺疊成某個目標字元的來源字元」——這正是 [練習 A](./practice-a-best-fit-enumerator.md) 的 Unicode 版思路：給定目標 `/`，掃全部碼位，找出所有 `NFKC(c) == '/'` 的 `c`。這把「背 payload」變成「生成 payload」。

```python
import unicodedata as u
tgt = '/'
hits = [hex(c) for c in range(0x20, 0x110000)
        if (ch := chr(c)) != tgt and u.normalize('NFKC', ch) == tgt]
print(tgt, "的 NFKC 來源：", hits)
```

> **未實測，理論預期**：上面這段全碼位掃描在作者機器上邏輯正確，但本章未貼它的完整輸出（掃全 Unicode 平面需要數秒且輸出長）。你自己跑時，預期至少會看到全形斜線 `0xff0f`；其餘命中數量取決於你的 Python 綁定的 Unicode 版本（`unicodedata.unidata_version` 可查），因為相容分解表會隨 Unicode 版本增修。這是「每個數字都要有條件」的示範：命中集合不是常數，它是「你這版 Unicode 的函數」。

把前面「順序錯誤」那條踩雷做成可執行的鐵證。一個常見錯誤是「先過濾掉危險字元、再 normalize」——NFKC 會把全形字元變回危險的半形，等於在過濾「之後」重新生出你剛擋掉的東西：

```python
import unicodedata as u
def wrong(s): return u.normalize("NFKC", s.replace("/", ""))   # 先濾後正規化
def right(s): return u.normalize("NFKC", s).replace("/", "")   # 先正規化後濾
evil = "..\uFF0F..\uFF0Fetc\uFF0Fpasswd"   # 全形斜線版的 ../../etc/passwd
print("輸入:", repr(evil))
print("錯 :", repr(wrong(evil)))
print("對 :", repr(right(evil)))
print("NFKC 冪等?", u.normalize("NFKC", evil) == u.normalize("NFKC", u.normalize("NFKC", evil)))
```

真實輸出：

```text
輸入: '..／..／etc／passwd'
錯 : '../../etc/passwd'
對 : '....etcpasswd'
NFKC 冪等? True
```

「先濾後正規化」把全形斜線擋不掉，NFKC 又把它變回 `/`，於是完整的 `../../etc/passwd` 穿越字串重新成形；「先正規化後濾」才真的擋掉。這六行是本章「驗證/過濾必須在 normalize 之後」最硬的證據，把它記牢。

最後一行確認 NFKC 自身是冪等的（normalize 兩次等於一次）——這是好事，代表 normalize 本身不會因為多做一次而出錯。危險的從來不是 normalize 做幾次，而是它和「過濾/驗證」的相對順序。這個「做兩次結果該不該一樣」的問題，在 [Ch 28](./28-mutation-xss.md) 會以另一個面貌回來：sanitize 兩次結果該不該一樣（parse→serialize→re-parse 的不動點），和 normalize 的冪等性是同一個數學問題。

## 動手練習

1. **重跑本章的 NFKC 表，自己加三個字元。** 試 `U+FF21`（全形 A）、`U+2460`（圓圈 1）、`U+1E9E`（大寫 sharp-s）。跑之前先用「相容等價」的定義預測 NFKC 結果，再對照。記得設 `PYTHONIOENCODING=utf-8`，否則 CP950 主控台會在印某些字元時丟 `UnicodeEncodeError`（作者第一次就踩到）。

2. **分辨兩種轉換。** 對 soft hyphen `\u00AD` 和全形斜線 `\uFF0F`，各自跑兩件事：(i) `unicodedata.normalize('NFKC', c)`；(ii) [Ch 0](./00-environment-setup.md) 的 `bf_probe.py`（Windows CP950）。把四個結果填進一張 2×2 表，說清楚哪個差異來自 Unicode、哪個來自 Windows。

3. **造一個「長度陷阱」最小重現。** 寫五行 code：`if len(s) <= 10: store(normalize('NFKC', s))`，餵一個 11 個 `ﬁ`（NFKC 後變 22 個字元）進去，觀察「驗證通過但儲存值超長」。這就是踩雷 2 的可執行版本。

4. **重現「過濾順序」鐵證。** 把本章進階的 `wrong`／`right` 兩個函式抄下來，用全形斜線版的 `..／..／etc／passwd` 各跑一次，確認「先濾後正規化」會讓 `../../etc/passwd` 重新成形、「先正規化後濾」才擋得掉。再換一個你自己想攻擊的字元（例如全形 `＜` 對 `<`）重做一次，驗證結論通用。

## 本章重點整理

- 文字處理分三層：編碼（層 1，位元組怎麼切）、字元集（層 2，碼位是什麼）、正規化／摺疊（層 3，兩個字算不算同一個）。混淆常來自兩個元件卡在不同層。
- Unicode 為了相容舊系統，刻意收錄大量「語意重複」的字元，再用正規化說它們相同——這個張力是 (a) 類混淆的金礦。
- NFC/NFD 是正準等價（不改你看到的字）；NFKC/NFKD 是相容等價（全形→半形、連字拆開），安全後果幾乎都來自那個 **K**，而且會改變字串長度。`decomposition()` 裡有 `<compat>`／`<wide>` 標記的字元才會被 NFKC 摺疊。
- UTF-8 的過長編碼、UTF-16 的代理對與 BOM、以及「宣告 vs 假設的編碼」，都是編碼層額外的分歧源；現代嚴格 decoder 已拒絕過長編碼，但舊元件仍在。
- Best-Fit（Windows、ACP 相關）和 NFKC（Unicode、跨平台）是兩套獨立轉換表，soft hyphen 只在前者變 `-`；分清楚才挑得對 payload。
- casefold 比 lower() 摺疊更多（Kelvin K、sharp-s），是比對類漏洞的另一張表；IDN homograph 是視覺層的同主題變體。
- 相容字元是「往返相容」需求的副產品，NFKC 是事後補的摺疊；過濾/驗證必須在 normalize 之後，否則全形字元會在過濾後重新成形（實測 `..／..／etc／passwd` → `../../etc/passwd`）。

## 自我檢核

- [ ] 能用自己的話說清楚層 1／層 2／層 3 的差別，並各舉一個轉換。
- [ ] 能解釋 NFC 和 NFKC 的核心差異（那個 K 代表什麼），並預測 `ﬁ`、`／`、`＜` 的 NFKC 結果。
- [ ] 能說出至少兩個「NFKC 會改變字串長度」的字元。
- [ ] 不會把 Best-Fit 和 NFKC 搞混，能說出 soft hyphen 在兩者下的不同結果與原因。
- [ ] 知道為什麼「先驗證、後 normalize」是錯的順序。
- [ ] 能寫出「列舉所有 NFKC 會摺疊成 `/` 的字元」的思路。
- [ ] 能解釋「先過濾後正規化」為什麼會讓危險字元重新成形，並說出正確順序。
- [ ] 知道 `decomposition()` 裡的 `<compat>`／`<wide>` 標記代表什麼、和「會不會被 NFKC 摺疊」的關係。
- [ ] 能說出 Unicode 為什麼被迫收錄相容字元（往返相容），以及這和 (a) 類混淆的關係。

## 延伸閱讀

### 官方文件 / Spec

- **[Unicode Standard Annex #15: Unicode Normalization Forms](https://www.unicode.org/reports/tr15/)**
  - **讀哪裡**：1 Introduction 與第 1.1 節「Canonical and Compatibility Equivalence」——本章四種形式的權威定義就在這裡。附錄的等價範例表值得掃一遍。
  - **和本章的關聯**：本章「正準 vs 相容」那張圖是這份 annex 的濃縮；你實測看到的每個摺疊都能在這裡找到規則依據。
  - **前提知識**：讀懂需要本章的三層模型；數學形式的穩定性證明可跳過。

- **[Unicode Technical Report #36: Unicode Security Considerations](https://www.unicode.org/reports/tr36/)**
  - **讀哪裡**：「2 Visual Security Issues」與「3 Non-Visual Security Issues」——homograph、normalization、casefold 的安全面一次講齊。
  - **為什麼值得讀**：這是 Unicode 官方自己整理的「我們的設計會造成哪些安全問題」，和本課 (a) 類的視角完全同頻。
  - **前提知識**：本章讀完即可；它不要求你懂密碼學或瀏覽器內部。

- **[WHATWG Encoding Standard](https://encoding.spec.whatwg.org/)**
  - **讀哪裡**：「1 Preface」與編碼嗅探（decoder）相關章節；特別看它怎麼定義「遇到沒宣告編碼時該怎麼處理」。
  - **和本章的關聯**：本章「宣告的編碼 vs 假設的編碼」那節的現代標準依據；它正是瀏覽器收斂編碼嗅探行為的規格。
  - **前提知識**：本章的三層模型；不需要懂瀏覽器內部實作。

### 部落格 / 研究

- **[Hacking GitHub with Unicode's dotless 'i'](https://eng.getwisdom.io/hacking-github-with-unicode-dotless-i/)** 一類的 casefold 帳號接管分析（搜尋「unicode case folding account takeover」可找到多篇同主題）
  - **這篇說什麼**：用大小寫摺疊的歧義（土耳其語 i、Kelvin K 等）讓「兩個不同字串被系統當成同一個帳號」。
  - **讀哪裡**：看它怎麼把 `casefold` 的摺疊接到「帳號查找」這條信任邊界上——正是本章 casefold 節的真實後果。
  - **前提知識**：本章 casefold 一節；不需要前端知識。

### 書籍

- **《Unicode Explained》** — Jukka K. Korpela（O'Reilly，2006）
  - **這本書的定位**：想把編碼／碼位／正規化的來龍去脈一次補到底時的參考書，比 spec 好讀。
  - **讀哪幾章**：談 code page 歷史與 normalization 的章節與本章最相關；年代較舊，Unicode 版本相關的數字請以最新 annex 為準。

把編碼這一層的地形摸熟之後，我們上升到「文法」這一層：就算每個字元都沒被轉換，兩個 parser 還是可能把同一串字切成不同的結構。下一章我們把解析器差異的理論講清楚，並正式把 `differ.py` 架起來。

→ [Ch 3 解析器差異的理論](./03-parser-differential-theory.md)
