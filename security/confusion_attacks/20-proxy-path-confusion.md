# Ch 20 — Proxy／path confusion 的 parser 視角

> **目標**：搞懂「proxy 與後端對同一個 path 的解讀不同」怎麼造成存取控制繞過與快取污染——path 參數、分號、編碼斜線 `%2F`、尾端處理，以及「快取鍵」與「轉送目標」不一致的機制。用一個最小 nginx 反向代理 + 後端的 Docker 靶，實際跑出「proxy 看到的 path 與後端看到的 path 不同」的分歧，真實輸出，收在「proxy 與後端 access log 比對、統一正規化、`AllowEncodedSlashes` 一致、快取鍵納入正規化路徑」的偵測與修補。

> **環境**：Docker（WSL2）起兩個 `nginx:1.27-alpine`——一個當前端反向代理（front）、一個當後端（backend，回傳它看到的 path）。容器名前綴 `cc-p3-`，front 對外埠 `18231`。front 用 `location = /admin` 做存取控制示意。全程自架，不碰任何外部系統。

## 為什麼需要這個？

前三章的分歧都發生在「一個元件內部，兩套解析規則打架」或「兩個函式庫對同一字串看法不同」。這一章把場景換成幾乎每個正式系統都有的架構：**反向代理（reverse proxy / CDN / API gateway）站在前面，後端應用躲在後面。** 這個架構引入一個新的信任邊界——**前端常常負責存取控制（「`/admin` 只有內網能進」）、路由、快取，而後端負責真正處理請求**。這個分工本身是好設計（把橫切關注點集中在邊界），但它暗含一個危險的假設：**前端和後端對「這個請求是什麼」有共同的理解**。一旦這個假設破裂——而 path 的正規化規則太多太雜，它很容易破裂——前端的保護就保護了一個「它以為的請求」，而後端處理的是「另一個請求」。

問題來了：前端和後端是兩個獨立的 HTTP 實作，它們對「這個請求的 path 到底是什麼」**各有一套正規化規則**。前端拿「它理解的 path」做放行決策、拿「它理解的 path」當快取鍵；後端拿「它理解的 path」決定回哪個資源。當兩者對同一串原始 bytes 解出不同的 path，就會出現兩種經典後果：

- **存取控制繞過**：前端認為這個 path 不是 `/admin`（放行），後端卻把它解析成 `/admin`（處理了敏感資源）。
- **快取污染／快取欺騙**：前端用「它看到的 path」當快取鍵存起來，後端卻回了「另一個 path」的內容——於是快取裡存了錯配的內容，毒害後續所有人。

這一章要做的，就是用真實的 nginx 靶把「proxy 與後端對 path 的認知不一致」這件事跑出來，讓你學會偵測它、知道該在哪一層統一正規化。注意我們的目標是「看懂機制、建立偵測」，不是給你一條打穿某個真實網站的路徑——所有實驗都在你自己起的 `cc-p3-` 容器上，用完就清掉。

這也是 Part 3 唯一用 Docker 真實網路元件（而非同行程函式庫）做差分的一章。為什麼值得花這個力氣起容器？因為 proxy confusion 的分歧**只在兩個真實元件之間才看得到**——你沒辦法用「在 Python 裡呼叫兩個函式」模擬「nginx 的 location 比對時機」對上「後端框架的路由解析」。這一章的實測也剛好給你一個教訓：**先跑再說**。網路上對這類漏洞最流行的解釋，在我們這組 nginx 靶上實測後會發現不完全對——不親手跑一遍，你會把一個似是而非的因果關係背下來。

一句話定位：Ch 17 是「一台機器內兩個函式對 path 分歧」、Ch 18 是「兩套規格對 URL host 分歧」、Ch 19 是「前後端對請求框界分歧」，本章是「前端與後端對『哪些 path 算同一個資源』分歧」。同一把差分的尺，第四次量不同的東西。

## 先建立直覺

把反向代理想成大樓警衛、後端想成樓內的辦公室。警衛有一張「禁止進入」名單（存取控制），上面寫著一個門牌：`/admin`。訪客遞單子，警衛比對名單決定放不放行。但問題是——**辦公室認得的「admin 這間房」，比警衛名單上那一個門牌寫法多得多**：`/admin/`（多一條斜線）、`/admin%2f`（編碼斜線）、`/ADMIN`（大小寫）、`/admin%2e`……辦公室全都當 admin 處理，警衛名單卻只寫了死板板的那一個 `/admin`。

```text
   訪客遞的單子：  /admin/   或  /admin%2f   或  /ADMIN
            │
      ┌─────┴──────────────────┐
      ▼                        ▼
   警衛(front/proxy)          辦公室(backend)
   名單只比對字面 "/admin"     「這些通通是 admin 這間房」
   這些寫法都「不等於 /admin」   照 admin 處理、回 admin 的內容
   → 放行                      →
      │                        │
      └──── 對「什麼算 admin」的認知不一致 ────┘
   警衛認得的 admin 寫法 ⊊ 辦公室認得的 admin 寫法
```

警衛放行的理由（「這張單子不在名單上」）和辦公室執行的動作（「這就是 admin」）建立在**對「哪些 path 算 admin」的不同認知**上——警衛用一個窄窄的字面集合、辦公室用一個寬得多的等價集合。這就是 proxy/path confusion 的本體。本章用 nginx 把這張圖變成可以跑的真實輸出。

這張圖的要點和 Ch 17 一致：危險的不是明目張膽的 `../../etc/passwd`（那會被擋），而是「在某一套規則下完全正常、卻落在另一套規則的覆蓋範圍之外」的等價寫法。警衛和辦公室對「什麼算 admin」的認知差多少，繞過的空間就有多大。

> 如果你對 Ch 17 的路徑正規化分歧還有印象，這一章是它的「跨元件版」——那裡是同一台機器上兩個正規化函式分歧，這裡是網路上兩個 HTTP 元件（加上 front 的 ACL 規則）對「什麼算同一個資源」認知不一致。骨架一樣。

## 核心概念：搭一個會分歧的最小靶

這一章的靶和前幾章不同——不是在一個 Python 行程裡呼叫兩個函式，而是起兩個真實的 nginx 容器、讓請求真的流過 proxy 到 backend。多這一層麻煩是必要的：proxy 的 `location` 比對時機、proxy 怎麼把 path 轉送給 backend，這些行為只有真實元件才有，模擬不出來。

我們要能同時看到「front 怎麼看這個 path」和「backend 怎麼看這個 path」。做法：backend 直接把它收到的 path 回給你，front 反向代理到 backend 並對 `/admin` 做存取控制。

backend 的 nginx 設定——把它看到的 path 原樣回傳：

```nginx
# backend.conf
server {
    listen 80;
    location / {
        add_header X-Backend-Raw "$request_uri" always;
        return 200 "BACKEND request_uri=$request_uri | decoded_uri=$uri\n";
    }
}
```

`$request_uri` 是後端收到的**原始** path（未解碼），`$uri` 是 nginx **解碼並正規化後**的 path——光是 backend 自己就有「raw vs decoded」兩個視角，這很重要。我們讓 backend 把兩個都印出來，就能看清「送進來的原始字串」和「backend 真正拿去找資源的字串」各是什麼；proxy confusion 的縫，往往就藏在這兩個視角、再乘上 front 的第三個視角之間。

這裡的 `location = /admin` 用了 `=`（精確比對修飾符），這是刻意的——它代表一種很常見、也很脆弱的 ACL 寫法：「只擋這個確切的 path」。真實世界裡大量的存取控制就是這樣寫的（「擋 `/admin`」「擋 `/internal/metrics`」），而本章要證明的就是這種寫法的盲點。

front 的 nginx 設定——對 `/admin` 擋下，其餘代理到 backend：

```nginx
# front.conf
server {
    listen 80;
    location = /admin {
        return 403 "FRONT blocked /admin\n";   # 存取控制示意
    }
    location / {
        proxy_pass http://cc-p3-backend:80;
    }
}
```

這兩份設定的分工要看清楚：backend 是「誠實的鏡子」，你問它什麼 path、它照實說它看到什麼；front 是「有規則的守門人」，只對精確的 `/admin` 說不。真實系統裡 backend 不會這麼乖（它會真的去處理資源），但「把它收到的 path 原樣回報」正是我們要的——這樣才能把 front 與 backend 的視角並排比較。

（容器名一律加 `cc-p3-` 前綴、front 對外只開 `18231`，是為了和你機器上其他東西隔開、用完好清。）用 Docker 起這兩個容器（WSL）：

```bash
docker network create cc-p3-net
docker run -d --name cc-p3-backend --network cc-p3-net \
  -v /tmp/cc-p3/backend.conf:/etc/nginx/conf.d/default.conf:ro nginx:1.27-alpine
docker run -d --name cc-p3-front --network cc-p3-net -p 18231:80 \
  -v /tmp/cc-p3/front.conf:/etc/nginx/conf.d/default.conf:ro nginx:1.27-alpine
```

然後用 `curl --path-as-is`（`--path-as-is` 讓 curl **不**先幫我們折 `..`、也不正規化 `%2f`，把原樣 path 送給 front；少了這個旗標，curl 會在本地先折一遍，你送出去的就不是你以為的那串了）探測各種 path，看 front 回 403（擋下）還是 200（代理過去），以及 backend 回報它看到的 path。

這個靶的精神是**把三個 path 視角擺在同一次請求上**：front 的授權決策（403/200）、backend 的 `$request_uri`（原始）、backend 的 `$uri`（解碼正規化）。proxy confusion 的分歧，就是這三個視角之間對不齊——而把它們同時印出來，分歧就無所遁形。這和前幾章「把兩個 parser 的結果並排」是同一招，只是這次的「parser」是真實的網路元件。

把靶跑起來後，接下來就是本章最重要的部分：對同一個 path 的各種等價寫法，逐條觀察 front 的授權決策與 backend 的資源解讀，親眼看縫在哪。

## 底層機制：逐條讀真實輸出

以下全是**真實輸出**（nginx 1.27.5，front 在埠 18231，backend 回報它看到的 path）。先看基準：

```text
----- front /admin -----
front status=403
```

直球 `/admin`：front 的 `location = /admin` 精準命中，回 403 擋下。存取控制如預期運作——這很重要，它證明我們的守門人「對它認得的寫法」是有效的，繞過不是因為守門人壞了，而是因為它認得的寫法太少。接下來每一個向量，都是在試「能不能用一個**辦公室仍當 admin、但警衛名單不認得**的寫法繞過」。

**① 尾端斜線 `/admin/` 與編碼斜線 `/admin%2f`——存取控制繞過的核心**：

```text
----- front /admin/ -----
front status=200
BACKEND request_uri=/admin/ | decoded_uri=/admin/

----- front /admin%2f -----
front status=200
BACKEND request_uri=/admin%2f | decoded_uri=/admin/
```

這兩行是整章的心臟。先看機制的關鍵事實：**nginx front 會把 URI 解碼、正規化之後才拿去比對 `location`**——`/admin%2f` 在 front 眼中會先解碼成 `/admin/`。所以：

- front 的 `location = /admin` 是**精確比對**，只命中字面的 `/admin`。`/admin/`（多一斜線）與 `/admin%2f`（解碼後也是 `/admin/`）都**不等於** `/admin`，於是 `= /admin` 不命中，請求掉進 `location /` 被代理出去。**警衛名單上只寫了 `/admin`，認不得 `/admin/`。**
- backend 收到請求：注意它的 `request_uri` 對 `/admin%2f` 仍是**原始的 `/admin%2f`**（nginx proxy 把原始 path 原樣轉送），而 backend 自己解碼後的 `decoded_uri` 是 `/admin/`——**backend 把它當 admin 目錄處理。**

這裡要你特別留意 `/admin%2f` 那一行 backend 的 `request_uri`：它是**原始的 `/admin%2f`**，不是 `/admin/`。這說明 nginx front 把 path **原樣**轉送給 backend（proxy_pass 未改寫 URI 時的行為），然後 backend 自己再解碼。也就是說，front 的授權判斷用的是「它自己解碼後的 `/admin/`」，而它丟給 backend 的卻是「原始的 `/admin%2f`」——front 的授權視角和它轉送出去的位元組之間，也有一層落差。

所以存取控制被繞過的真正原因，**不是** front 和 backend 對 `%2f` 解碼方式不同（在這組 nginx↔nginx 設定裡，兩者最終都把它看成 `/admin/`），而是：**front 的授權規則只認得一個窄窄的字面 `/admin`，而 backend 把一整族等價寫法（`/admin/`、`/admin%2f`→`/admin/`）都當成同一個 admin 資源。** 授權決策用的「path 身分」比資源決策用的「path 身分」窄——縫就在這個落差裡。

**② 大小寫 `/ADMIN`**：

```text
----- front /ADMIN -----
front status=200
BACKEND request_uri=/ADMIN | decoded_uri=/ADMIN
```

`/ADMIN`：front 的 `= /admin` 大小寫敏感，不命中 → 代理過去；backend 的 path 是 `/ADMIN`。如果 backend 跑在大小寫**不**敏感的檔案系統或路由（Windows、某些框架），`/ADMIN` 就等於 `/admin`——又一次「警衛認得的寫法 ⊊ 辦公室認得的寫法」。大小寫是最容易被忘記的等價類。

**③ 編碼點 `%2e`**：

```text
----- front /admin%2e -----
front status=200
BACKEND request_uri=/admin%2e | decoded_uri=/admin.
```

`%2e` 是編碼的 `.`。front 解碼後是 `/admin.`，不等於 `/admin` → 代理過去；backend 看到 `/admin.`。這本身不直接是 admin，但它示範「編碼字元在不同環節的解碼時機不同」會再生一層變體——若鏈路上某一跳把尾端 `.` 剝掉（如 Ch 17 的 Windows 尾端點），`/admin.` 又會塌回 `/admin`。

**④ `..%2f` 被 nginx 擋下（一個「安全的」對照）**：

```text
----- /static/..%2f..%2fadmin -----
front status=400
400 Bad Request
```

這組是用來校準你對 nginx 防護的認知的。`/static/..%2f..%2fadmin`：front 的 nginx 把 `%2f` 解碼、發現 `..` 會爬出根，直接回 400。這是個好對照——nginx **對某些**編碼 traversal 有防護，但（見 ①）對 `/admin/`、`/admin%2f` 這種「不爬出根、只是落在 ACL 規則的覆蓋範圍之外」的寫法並沒有擋。**防護存在不代表防護完整**；縫藏在「它擋的」和「它沒擋的」之間。

把五個向量的 front 決策並成一張表（**真實 status code**）：

```text
   front /admin     -> 403   （唯一被擋下的）
   front /admin/    -> 200
   front /admin%2f  -> 200
   front /ADMIN     -> 200
   front /admin%2e  -> 200
```

你可以把這五行想成對守門人的一次「同義詞攻擊」：admin 這間房有五個同義的門牌寫法，守門人的名單只收錄了一個。攻擊者不需要任何花俏技巧，只要把門牌換個等價寫法就進去了。

一目了然：`= /admin` 這條 ACL 只擋下了五個寫法裡的一個。其餘四個都通過了 front、到達 backend，而其中 `/admin/`、`/admin%2f`（→`/admin/`）、`/ADMIN`（大小寫不敏感後端）都會被 backend 當成 admin 資源。**一條寫死字面的 ACL，對上一個認得整族等價寫法的後端——這就是繞過的全部。**

> **為什麼要強調這個區別？** 因為網路上流傳的 proxy/path confusion 常被簡化成「proxy 不解碼 `%2f`、backend 解碼」。那在**某些異質鏈路**（例如會把 `%2f` 原樣轉送、且自己不解碼就拿去路由的 proxy，配上會解碼的 backend）確實成立——那正是 Apache `AllowEncodedSlashes`、Tomcat `ALLOW_ENCODED_SLASH` 等政策不一致造成的。但在我們這組 nginx↔nginx 靶上，實測顯示 front 其實會解碼，真正的縫是「精確字面 ACL vs 等價路徑族」。兩種都是 proxy/path confusion，根因都是「對 path 身分的認知不一致」，只是落點不同。**先跑再說**的好處就在這——實測擋下了一個似是而非的解釋。

## 進一步：快取鍵與轉送目標不一致

前面講的是「授權」這個收割點。但同一個 path 分歧還有另一個更陰險的收割點——**快取**。快取之所以特別危險，是因為它的影響會**外溢**：授權繞過只影響發出那個請求的攻擊者自己，快取卻是**共用的**，一次錯配就會回給後續所有命中同一個鍵的使用者。

存取控制繞過是「front 放行 vs backend 執行」的分歧。**快取污染**是同一個分歧的另一種收割方式——這次卡在「front 用什麼當快取鍵 vs backend 回什麼內容」。

```text
   請求 /static/foo.js%2f..%2fadmin   （示意，實際向量依元件而定）
            │
   front(快取層)：用「它看到的 path」當快取鍵
     鍵 = /static/foo.js...  （看起來是個無害的靜態檔，可快取）
            │  轉送給 backend
            ▼
   backend：解碼/正規化後回的卻是 /admin 的內容
            │
            ▼
   front 把「/admin 的內容」用「/static/foo.js 的鍵」存進快取
     → 之後每個請求 /static/foo.js 的人都拿到 admin 內容（快取污染）
   或反過來：敏感內容被以公開鍵快取 → 快取欺騙(cache deception)
```

這張圖的 `/static/foo.js%2f..%2fadmin` 是**示意**向量，實際能否成立取決於你鏈路上各元件的正規化與可快取性判斷規則；重點不在這個具體字串，而在「可快取性的判斷依據」和「內容的決定依據」是不是同一個正規化後的 path。

反過來的方向是**快取欺騙（cache deception）**：攻擊者誘導受害者請求一個「看起來可快取」的 URL（例如 `/account/info.css` 這種帶靜態副檔名的寫法），proxy 的可快取性判斷看副檔名覺得「靜態、可快取」，backend 卻把它正規化／路由成 `/account/info`（受害者的敏感個資頁）並回傳敏感內容；proxy 於是把**受害者的敏感內容**用一個**攻擊者也能請求的公開鍵**存進快取，攻擊者隨後讀那個鍵就拿到別人的資料。污染（poisoning）和欺騙（deception）是同一個「鍵 vs 內容」分歧的兩個方向：一個往快取塞壞內容害別人，一個從快取撈別人的好內容。

機制的核心是一句話：**快取鍵用的 path，和決定回傳內容的 path，是經過不同正規化的兩個值。** front 覺得「這是可快取的靜態資源」（看鍵），backend 卻回了動態/敏感內容（看它正規化後的 path）。只要這兩個 path 的正規化規則不一致，快取就會存進錯配的內容。這和 ① 的存取控制繞過是**同一個 path 分歧**，差別只在「收割點」是快取而非授權檢查。

換個角度說，①（授權）、快取污染、快取欺騙，三者是同一個「path 身分不一致」的分歧被三種元件分別收割的結果：授權檢查收割它得到「繞過」，快取寫入收割它得到「污染」，快取讀取收割它得到「欺騙」。你只要在鏈路上消除那個分歧（讓每個元件對 path 身分有共同理解），三種後果一起消失——這就是為什麼本章的修補不是分別補三個洞，而是補那**一個**根因。

> **影響等級（概念帶過）**：path 分歧跨到信任邊界時，典型後果是 **存取控制繞過（摸到前端以為擋住的資源）** 與 **快取污染／快取欺騙（毒害共用快取、或讓敏感內容被公開快取）**。後者會波及所有共用該快取的使用者。把它打成完整的快取污染鏈屬 [`web_exploitation`](../web_exploitation/22-web-cache-poisoning.md) 的攻擊視角，本章只到「分歧是入口」。再接一句 [Ch 19](./19-request-smuggling-as-differential.md)：框界分歧（請求邊界錯位）和 path 分歧（同一請求內 path 認知不一致）常被串在一起打快取——smuggling 把攻擊者的內容塞進別人的連線、path confusion 決定它被用什麼鍵快取。兩者都是本課骨架在 proxy 架構上的不同切面。

把一個關鍵事實再釘一次，因為它和直覺相反：**這五個繞過向量，front 和 backend 其實最終都把它們解碼/正規化成同樣的東西**（`/admin%2f` 兩邊都看成 `/admin/`）。所以繞過不是「兩個元件解碼不同」，而是「front 的那條 ACL 規則只涵蓋等價類裡的一個代表元，而等價類有很多個代表元」。看清這點，你就不會把力氣花在「讓兩個元件解碼一致」（它們已經一致了），而會花在「讓 ACL 比對的是正規化後的等價類、而非某一個字面」。

把前面所有向量整理成一張對照表，一眼看清 front 的授權規則和 backend 的資源認知各自涵蓋哪些寫法。

## 對比與取捨

| 請求 path | front（`location = /admin` 的決策）| backend 看到的 `decoded_uri` | 結果 |
|---|---|---|---|
| `/admin` | 精確命中 → 403 | — | 擋下（基準）|
| `/admin/` | 解碼後是 `/admin/`，≠ `/admin` → 放行 | `/admin/` | **ACL 繞過** |
| `/admin%2f` | 解碼後是 `/admin/`，≠ `/admin` → 放行 | `/admin/` | **ACL 繞過** |
| `/ADMIN` | 大小寫敏感，≠ `/admin` → 放行 | `/ADMIN` | 大小寫不敏感後端則繞過 |
| `/admin%2e` | 解碼後是 `/admin.`，≠ `/admin` → 放行 | `/admin.` | 若尾端點被塌回則繞過 |
| `/static/..%2f..%2fadmin` | 解碼後 `..` 爬出根 → 400 | （沒到）| front 有擋這類 |

（`/admin%2e` 這列標「若尾端點被塌回」是因為在純 nginx 下 `/admin.` 未必等於 `/admin`，但若鏈路上有會剝尾端點的環節（如 Ch 17 的 Windows 後端），它就塌回 `/admin`——是否可利用取決於後端，故標條件。）

讀這張表：**front 的授權規則認得的 path 集合（只有字面 `/admin`），比 backend 當成 admin 資源的 path 集合（`/admin`、`/admin/`、`/admin%2f`、大小寫變體…）窄得多。** 關鍵不在「誰解碼誰不解碼」，而在「授權用的 path 身分」和「資源用的 path 身分」是不是同一個等價類。偵測與修補就是要把這兩個等價類在整條鏈路上對齊。

以下這些坑，每一個都是真實系統中「明明擋了、卻還是被繞」的常見原因。

## 踩雷集錦

1. **存取控制與內容決策基於不同的 path 身分**：授權用窄的字面集合、backend 用寬的等價集合，是 ① 的成因。兩者必須基於**同一個正規化後的 path**（同一個等價類）。
2. **以為 `location = /admin` 擋得住所有 admin**：它只擋「字面等於 `/admin`」的那一種。`/admin/`、`/admin%2f`、`/ADMIN`（大小寫）、`/admin%2e` 全繞過。存取控制別綁在單一字面 path 上，要用正規化後的 path + 涵蓋整個子樹的規則。
3. **front 與 backend 的 `AllowEncodedSlashes`／編碼斜線政策不一致**：在**異質**鏈路裡，一邊把 `%2f` 原樣轉送並據以路由、另一邊解碼，是另一種 proxy confusion 的根。兩邊要設成相同政策（最好都「不接受編碼斜線」）。
4. **快取鍵只用 raw path、不正規化**：快取鍵必須是「正規化後的 path」，且和 backend 決定內容用的 path 同一套正規化，否則就是快取污染的溫床。
5. **只在 front 擋、信任 backend 不會被直接存取**：如果 backend 能被繞過 front 直連，或 front 的正規化和 backend 不同，存取控制就是漏的。縱深防禦：backend 自己也要能擋敏感資源。
9. **`--path-as-is` 的反面**：測試時若忘了用 `--path-as-is`，curl 會先在本地正規化你的 payload，你送出的根本不是你以為的字串，測試就白做了。偵測工具送 raw path 時務必確認客戶端沒有偷偷幫你正規化。
6. **`..` 擋了就以為 path 安全**：④ 顯示 nginx 擋 `..%2f` 爬出根，但 `/admin/`、`/admin%2f`（不爬出根）照樣繞過 ACL。擋 traversal ≠ 消除 path 分歧。
7. **可快取性判斷只看副檔名**：`/account/info.css` 看起來是靜態檔就快取，backend 卻回動態敏感內容——快取欺騙的根。可快取性要基於正規化後的 path 與真實的 Content-Type/Cache-Control，不是 URL 長得像什麼。
8. **只擋一種編碼、忘了雙重編碼**：擋了 `%2f` 卻漏 `%252f`（`%25`=`%`，解一次變 `%2f`、再解一次變 `/`）。解碼次數在鏈路上不一致時，雙重編碼又是一層分歧——這正是「只解碼一次、且各跳一致」為什麼重要。

## 進階：再往深一層

真實鏈路常常不只兩層（CDN → WAF → reverse proxy → app），每一跳都可能有自己的 path 正規化與自己的 ACL，**分歧會逐跳累積**：

```text
   CDN ──► WAF ──► reverse proxy ──► app
    ↑       ↑          ↑              ↑
   快取鍵   ACL        路由/ACL        資源解析
   每一層對「同一個 path」各有一套正規化與各自的規則，
   任兩層的「等價類」只要對不齊，就是一條縫。
```

最穩的偵測是「在每一跳記下它看到的 path 與它做的決策，端到端比對」——這就是下面偵測段的 access log 比對。層數愈多，愈不能靠「每層各自加規則」，愈要靠「最前端一次正規化、全鏈共用」。

在我們的靶上，分歧落在「ACL 字面 vs 後端等價類」；但換一組元件，分歧可能就落在「編碼斜線的解碼時機」。這正是為什麼偵測不能只背一種 payload——你要量的是「你這組特定元件之間的分歧在哪」，而不同組合的答案不同。

編碼斜線這個點特別值得深挖，因為各家預設不同：Apache httpd 有 `AllowEncodedSlashes`（預設 `Off`，會把帶 `%2f` 的請求直接 404；設 `On` 或 `NoDecode` 行為又不同）；Tomcat 有 `ALLOW_ENCODED_SLASH`；nginx 預設不把 `%2f` 解碼成路徑分隔（但 `$uri` 會解碼成 `/` 字元，如 ① 所見）。**同一個 `%2f`，鏈路上每一跳的政策可能都不同**——這是為什麼它是 proxy confusion 的頭號向量。修補的第一步往往就是「把整條鏈路的編碼斜線政策統一、且傾向直接拒絕」。

```text
   同一個 %2f 走過鏈路：
   CDN(不解)  →  proxy(不解)  →  app(解成/)
      看到 %2f       看到 %2f        看到 /
   前兩跳拿 %2f 做決策，最後一跳拿 / 回內容 → 分歧在最後一跳現形
```

這一點對架構選型有直接影響：如果你的鏈路混用了不同廠牌的 proxy 與 app server（很常見），`%2f` 的政策分歧幾乎是預設會發生的，因為沒有人規定它們要一致。所以「盤點每一跳的編碼斜線政策」應該是你接手任何 proxy 架構時的例行檢查項——這不是攻擊者才做的事，是維運者本來就該掌握的鏈路事實。

更廣地說，這和 Ch 17 的路徑分歧、Part 2 的 Apache filename confusion 是同一家族——凡是「一個 path 字串經過多個會各自正規化的環節」，就有 confusion。你在這章學到的「每一跳記 path、端到端比對」對它們全都適用。

### 為什麼「統一正規化」比「加更多 ACL 規則」根本

遇到 `/admin%2f` 繞過，直覺反應是「那我把 `/admin/`、`/admin%2f`、`/ADMIN` 也加進 ACL」。這條路走不完——等價寫法是**組合爆炸**的：大小寫 × 尾端斜線 × 各種編碼（`%2f`、`%2e`、雙重編碼 `%252f`）× 分號參數 × Unicode 等價……你永遠會漏一個。正解是反過來：**先把 path 正規化成唯一的規範形式，再用一條規則比對。** 把「無窮多種寫法」收斂成「一種形式」之後，`= /admin` 這種精確比對才真正安全，因為所有等價寫法在比對前都已經塌成同一個字串。這就是本課反覆講的「單一真相來源」：不是堆規則去追無窮的變體，而是先消滅變體。

```text
   堆規則（走不完）：          正規化（收斂）：
   擋 /admin                  任何寫法 ──正規化──► /admin ──一條規則──► 擋
   擋 /admin/                       (大小寫、斜線、
   擋 /admin%2f                      編碼、分號 全塌成同一形式)
   擋 /ADMIN ... 永遠漏一個
```

## 動手練習

> 跑完記得清掉容器與網路：`docker rm -f cc-p3-front cc-p3-backend && docker network rm cc-p3-net`（在 WSL 執行）。本章的靶只是為了看分歧，不是長期服務。

1. 把本章的 `backend.conf` / `front.conf` 用 Docker 起起來（容器名前綴 `cc-p3-`、front 埠 `18231`），用 `curl --path-as-is` 重跑 ①②③④，確認你機器上的 nginx 輸出和本章一致。
2. 在 front 與 backend 都開 `access_log` 並記 `$request_uri`／`$uri`，對 `/admin%2f` 比對兩邊——你會發現 path 字串**其實一致**（都是 `/admin/`）。這正是本章要你學會的細節：真正該比的不是 path 字串，而是「front 放行了」對上「backend 當它是 admin 資源」。想清楚為什麼只比 path 字串會漏掉這個洞。
3. 把 front 的存取控制從 `location = /admin` 改成「先正規化（`merge_slashes on` 等）再比對」，看能不能擋住 `/admin%2f`；想清楚為什麼「統一正規化」比「加更多字面規則」根本。
4. （延伸）把 backend 換成一個會把 `;` 當 path parameter 剝掉的框架（如某些 Java servlet 容器），重跑 `/admin;foo`，看 front 與 backend 對「資源是什麼」的分歧更明顯——這時 front 看到 `/admin;foo`、backend 眼中資源是 `/admin`，就成了字串真正不一致的經典 proxy confusion。
5. 把偵測骨架 `is_bypass` 包成一個會餵一組向量、自動列出所有 `is_bypass=True` 的小工具，放進 CI；每次改動 front ACL 或換 backend 都重跑，確保沒有新的等價寫法漏網。

## 收在偵測與修補

### 偵測：proxy 與後端 access log 比對

proxy confusion 的偵測有一個反直覺的前提：**光比對兩邊的 path 字串往往不夠**（本章實測就顯示 nginx↔nginx 兩邊 path 字串其實一致）。要抓到它，得比對「決策」而非只比「字串」。

最直接、最可靠的偵測是**把鏈路上每一跳看到的 path（以及它做的授權決策）都記進 log，端到端比對**。在 front 與 backend 都加上 `log_format` 記 `$request_uri` 與 `$uri`、用 `X-Reqid` 標頭串起同一個請求，對 `/admin%2f` 的 **真實 log 輸出**：

```text
=== FRONT ===
FRONT   reqid=R1 request_uri="/admin%2f" uri="/admin/"
=== BACKEND ===
BACKEND reqid=R1 request_uri="/admin%2f" uri="/admin/"
```

注意一個反直覺的點：front 和 backend 的 `request_uri`／`uri` **其實一致**（都是 `/admin%2f`→`/admin/`）——所以光比對「兩邊的 path 字串」在 nginx↔nginx 這組並不會報警。真正該比對的是「**front 的授權決策**（這個請求被 `= /admin` 擋了嗎？沒有，它放行了）」對上「**backend 把它當成什麼資源**（`/admin/`，admin 目錄）」。換句話說，偵測要比的是：

1. **「front 放行了什麼 path」對上「backend 把它當成什麼受保護資源」**。把 front 的「未被 ACL 擋下而放行」的請求，和 backend 的「decoded_uri 命中受保護前綴（如 `/admin`）」交叉比對——凡是「front 放行、但 backend decoded 後是受保護資源」的請求，就是一條 ACL 繞過的縫。這比單純比對 path 字串更能抓到本章這種「字串一致、但授權與資源的等價類不一致」的情形。
2. **把這個比對自動化**：寫一個小工具，餵一組 path 向量（`/admin/`、`%2f`、`%2e`、大小寫、`;`、雙重編碼）給 front，記錄「front 是否放行（status≠403）」與「backend 的 decoded_uri 是否命中受保護前綴」，兩者同時成立就標成繞過。骨架和前幾章的差分器一致——「parser」換成「front 的授權決策」與「backend 的資源解讀」：

```python
# 偵測骨架：front 放行 + backend 當受保護資源 = ACL 繞過
PROTECTED = ("/admin",)
def is_bypass(front_status, backend_decoded_uri):
    front_allowed = front_status != 403
    backend_protected = any(backend_decoded_uri.rstrip("/").startswith(p)
                            for p in PROTECTED)
    return front_allowed and backend_protected
# 對 /admin%2f：front_status=200, backend_decoded=/admin/ → is_bypass=True
```

餵一組向量跑它，凡 `is_bypass=True` 的就是一條該修的縫——這把偵測從「比對 path 字串」升級成「比對授權決策 vs 資源解讀」，才抓得到本章這種字串一致卻授權不一致的情形。
3. **告警樣態**：正常流量裡「front 放行的請求」幾乎不會「在 backend 命中受保護前綴」；一旦出現這種組合，就是高訊噪比的高危訊號，記錄並阻擋。把它接到你現有的 request-id 追蹤（front 與 backend 共用同一個 `X-Request-Id`）上，就能在事後對任一可疑請求還原它在每一跳的 path 與決策。

這個偵測和前三章一脈相承：它不需要你預先知道攻擊者會用哪個 payload，只需要定義「什麼算受保護資源」，剩下的「front 放行卻打到受保護資源」的落差就是你的告警集合——又一次「分歧即訊號」在防禦側的落地。

### 修補：統一正規化、政策一致、快取鍵納入正規化路徑

偵測告訴你「有縫」，修補是把縫補在對的那一層。proxy confusion 的修補有一個常見的錯誤方向（在每個元件各自加規則）和一個正確方向（最前端一次正規化），兩者的差別決定你是疲於奔命還是一勞永逸。

修補的心法一句話：**不要在每個元件各自判斷「這是什麼 path」，要在最前端判斷一次、全鏈路沿用。** 下面四條都是這句話的具體化。

1. **統一正規化（單一真相來源）**：在鏈路最前端把 path 正規化成**一種**規範形式（解碼一次、折 `.`/`..`、處理 `;`、統一大小寫），之後整條鏈路都用這個形式做決策與路由，不要讓每一跳各自再正規化。存取控制與內容決策必須基於同一個正規化後的 path。
2. **編碼斜線政策一致**：把 front 與 backend 的 `%2f` 政策設成相同——最乾淨的是**直接拒絕**帶編碼斜線的請求（Apache `AllowEncodedSlashes Off` 會 404、或在接入層以 400 拒絕），而不是「一邊解一邊不解」。
3. **快取鍵納入正規化路徑**：快取鍵要用「正規化後的 path」，且和 backend 決定內容用的 path 同一套正規化；可快取性的判斷（「這是靜態資源嗎」）也要基於正規化後的 path 與真實回應標頭，別被 `.js%2f..` 這種偽裝騙過。並對帶 Cookie／Authorization 的回應預設不快取，避免把個人化內容存成共用。
4. **存取控制別綁單一字面 path**：用正規化後的 path 配合「前綴/樹狀」規則，並在 backend 自己也擋一層敏感資源（縱深防禦），不要假設「前端擋住了就一定到不了」。

把這四條排個優先序：**第 1 條（最前端單一正規化）是因治**，做到了，第 4 條的 ACL 才有穩固的地基；第 2 條（編碼斜線政策一致、傾向拒絕）封掉異質鏈路那條縫；第 3 條（快取鍵用正規化 path）專治快取污染/欺騙。四條的共同精神只有一句：**讓整條鏈路對「這個 path 是什麼、算不算受保護資源」只有一種答案。** 這正是 [Ch 39](./39-defense-strict-parsing.md) 會系統化的「單一真相來源」在 proxy 架構上的樣子。

## 本章重點整理

- Proxy/path confusion 是 path 分歧的跨元件版：**front（做存取控制/路由/快取）與 backend（決定內容）對「哪些 path 算同一個資源」認知不一致**。
- 授權繞過、快取污染、快取欺騙是同一個「path 身分不一致」被三種元件分別收割的結果——消除根因，三者一起消失。
- 頭號向量是編碼斜線 `%2f`——front 用未解碼字串比對（不命中 `/admin` → 放行）、backend 解碼成 `/`（當成 `/admin/` 處理），存取控制就被繞過；同一分歧卡在快取鍵上就是快取污染。
- 實測教訓：流行的「proxy 不解碼 %2f、backend 解碼」解釋在 nginx↔nginx 這組並不成立（兩者都解碼），真正的縫是精確字面 ACL vs 後端等價類——異質鏈路才會出現解碼時機的分歧。**先跑再說**。
- 偵測＝比對「front 的授權決策」對上「backend 的資源解讀」（不只是比 path 字串）；修補＝最前端單一正規化、編碼斜線政策一致（傾向拒絕）、快取鍵用正規化後 path、backend 自身也擋敏感資源。

## 自我檢核

- [ ] 能解釋 `/admin%2f` 為什麼 front 放行、backend 卻當 `/admin/`，以及這為什麼是存取控制繞過
- [ ] 知道「快取鍵用的 path」與「決定內容的 path」正規化不一致如何造成快取污染
- [ ] 能說出 `/admin/`、`%2f`、`%2e`、大小寫各自為什麼繞過精確字面 ACL
- [ ] 知道「授權繞過、快取污染、快取欺騙」是同一個 path 身分分歧的三個收割點
- [ ] 知道為什麼「擋了 `..` traversal」不等於「消除了 path 分歧」
- [ ] 能用 access log 比對做出 proxy confusion 的偵測，並說明修補為什麼要「最前端單一正規化」
- [ ] 知道為什麼「堆更多 ACL 規則」追不完等價寫法，而「先正規化再比對」才根本
- [ ] 能說明「在 nginx↔nginx 這組，分歧不是 %2f 解碼時機，而是 ACL 字面集合 vs 後端等價類」，以及異質鏈路裡 %2f 解碼時機才成立

## 延伸閱讀

### 官方文件 / Spec

- **[nginx `location` 與 `proxy_pass` 文件](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)**
  - **讀哪裡**：`location` 的比對規則（`=`、前綴、regex）與 `merge_slashes`；理解 front 是用「比對當下的字串」做決策
  - **和本章的關聯**：本章 front 的 `location = /admin` 行為就是照這份；讀它你會明白為什麼 `/admin%2f` 不命中
- **[Apache `AllowEncodedSlashes` 指令](https://httpd.apache.org/docs/2.4/mod/core.html#allowencodedslashes)**
  - **讀哪裡**：`Off`/`On`/`NoDecode` 三種值的行為差異
  - **注意**：預設 `Off` 會對含 `%2f` 的 URL 回 404——這本身就是「拒絕編碼斜線」的一種修補，但鏈路上其他元件政策不同就會重新開縫

### 部落格 / 研究

- **[Web Cache Entanglement / Cache Poisoning 系列](https://portswigger.net/research/web-cache-entanglement)** — James Kettle（PortSwigger）
  - **這些說什麼**：快取鍵與實際內容不一致如何造成快取污染——本章「快取鍵 vs 轉送目標」分歧的攻擊視角版
  - **讀哪裡**：講快取鍵組成與正規化那幾節；PoC 屬攻擊面，理解機制即可
  - **為什麼值得讀**：它把「快取鍵用的 path 和決定內容的 path 不是同一個」講得很透，正是本章修補第 3 條要防的

- **[Breaking Parser Logic!（Orange Tsai）/ 各家 path confusion 研究](https://blog.orange.tw/)** — Orange Tsai 的部落格
  - **這些說什麼**：reverse proxy 與後端對 path 的解讀差異如何造成 ACL 繞過與 SSRF——本章跨元件 path 分歧的研究脈絡
  - **讀哪裡**：找 proxy / path 相關的文章，對照本章的 nginx 實測；注意它的 PoC 屬攻擊面，理解機制即可

### 書籍

- **《Web Application Security》— Andrew Hoffman（O'Reilly, 2020）**
  - **這本書的定位**：把存取控制、快取、縱深防禦放在工程框架裡講，適合把本章的 log 比對偵測接到整體監控
  - **讀哪幾章**：談存取控制與快取的章節，和本章「最前端單一正規化」的修補互補

### 相關課程

- **[`web_exploitation` — `22-web-cache-poisoning`、`23-web-cache-deception`、`25-smuggling-cache-chains`](../web_exploitation/22-web-cache-poisoning.md)**：那門課從攻擊視角把 path/快取分歧打成完整的污染與欺騙鏈；本章補上「它就是跨元件的 path parser differential」的定位與偵測／修補視角。
- **[`code_auditing`](../code_auditing/README.md)**：審計時怎麼找出「存取控制用的 path 變數」和「決定內容的 path 變數」是不是同一個、中間經過幾次解碼——本章的分歧在原始碼層就是「兩個 path 變數來自不同正規化」。

做完這章，回頭看 Part 3 的四章，你會發現自己其實只學了一個概念、練了四遍手：定義「把輸入解析成可比較結果的視角」、接兩個以上實作、比對、標分歧、對準信任邊界、收在單一真相來源的修補。格式從路徑到 URL 到 HTTP 框界到跨元件 path，尺沒變過。

Part 3 到此把「路徑與 URL」這一族格式的分歧走完了：路徑正規化（Ch 17）、URL host（Ch 18）、HTTP 框界（Ch 19）、跨元件 path（Ch 20）——四章用的是同一把差分的尺。練習 C 會讓你把其中最可工程化的 URL parser 分歧做成一個能放進 CI 的差分測試器。做完它，你就有了一個會持續守望 URL 攻擊面的工具。

→ [練習 C：URL parser 差分測試器](./practice-c-url-parser-differ.md)
