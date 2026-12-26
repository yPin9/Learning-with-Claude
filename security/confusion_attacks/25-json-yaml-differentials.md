# Ch 25 — JSON／YAML 解析差異

> **目標**：搞懂 JSON／YAML 這對「看起來很單純」的格式藏了哪些歧義機制——重複鍵（duplicate key）不同 parser 取首或取尾、型別混淆（type confusion）、YAML 1.1 的 `no`→`false`（Norway 問題）、八進位與浮點的隱式轉型。用 Python `json`／`PyYAML` 與 Node 對同一份輸入做差分、貼真實輸出。影響（授權欄位被不同元件讀成不同值）概念帶過。收在：差分測試、schema 驗證、嚴格 parser、拒絕重複鍵、`yaml.safe_load`、跨服務統一 parser。

> **環境**：WSL2 Ubuntu（Python 3.10.12、`PyYAML` 5.4.1）、Windows（Node.js v22.4.1）。輸出皆實測。

## 為什麼需要這個？

前面四章在 XML 的深淵裡爬——實體、C14N、簽章、parser differential。走出來看 JSON，你大概會鬆一口氣：沒有 DTD、沒有實體、沒有 C14N、沒有「文件改寫自己」。JSON 的文法用一張小圖就畫得完。

但「文法簡單」不等於「沒有歧義」。JSON 的歧義不在文法的表達力，而在**文法沒有把某些情況講死，於是各 parser 自己決定**——這正是 [Ch 3](./03-parser-differential-theory.md) 的「規格留白」。最經典的就是重複鍵：`{"a":1,"a":2}` 合不合法？該取哪個？JSON 規格（RFC 8259）說「鍵應該唯一」，但沒規定遇到重複時 parser 該怎麼辦——於是有的取首、有的取尾、有的全保留、有的報錯。四種行為，全都「合規」。

YAML 更糟，因為它為了「對人友善」加了大量隱式轉型：`no` 自動變成布林 `false`、`1.20` 變成浮點 `1.2`、`00123` 變成八進位。這些「貼心」正是 [Ch 3](./03-parser-differential-theory.md) 講的 Postel's law 黑暗面——為了寬容接受，parser 替你猜型別，而猜法沒有跨實作標準。

這一章的價值在於：**JSON／YAML 是現代系統傳遞授權決策的主要載體**（API token 的 claim、設定檔的權限、微服務之間的訊息）。當「做授權檢查的元件」和「做實際動作的元件」用不同的 parser 讀同一份 JSON／YAML，一個 `role` 欄位可以被讀成兩個值——這就是 confusion 攻擊在最日常的格式上的落點。

## 先建立直覺

把 JSON 物件想成一疊便利貼，每張寫「鍵: 值」。規格說「別貼兩張同名的」，但沒說「如果真的貼了兩張，該聽哪張」。於是：

```text
   {"role": "user", "role": "admin"}
        │
   ┌────┴─────────────────────────────┐
   ▼                                   ▼
  parser A：「聽最後一張」            parser B：「聽第一張」
   role = admin                       role = user

   授權檢查元件用 B：看到 user，「一般權限，放行這個無害操作」
   執行元件用 A：      看到 admin，「以 admin 身分執行」
        → 同一份 JSON，一個欄位，兩個值 = confusion
```

YAML 的直覺則是「一個太聰明的助理」：你寫 `country: NO`（想表示挪威的國碼），它自作主張理解成 `country: false`（因為 YAML 1.1 把 `NO` 當布林）。你以為傳了字串，對方收到布林——型別在你沒察覺時被改了。

> 這兩種歧義都是 [Ch 1](./01-confusion-overview.md) 歧義五來源的實例：重複鍵是「規格留白」，YAML 隱式轉型是「容錯／過度貼心」。差分測試（[Ch 3](./03-parser-differential-theory.md)）照樣是看穿它們的工具。

## 核心概念：JSON 重複鍵——取首 vs 取尾

直接做出分歧。同一份 JSON，看 Python `json` 的不同取法：

```python
# ch25_json_yaml.py（節錄）
import json
blob = '{"role": "user", "role": "admin"}'
print("json.loads (預設)     ->", json.loads(blob))
def take_first(ps):
    d = {}
    for k, v in ps:
        if k not in d: d[k] = v
    return d
print("json 取首 (hook)      ->", json.loads(blob, object_pairs_hook=take_first))
print("json 偵測重複鍵       ->", json.loads(blob, object_pairs_hook=list))
```

真實輸出：

```text
json.loads (預設)          -> {'role': 'admin'}
json 取首 (hook)           -> {'role': 'user'}
json 偵測重複鍵 (看 pairs) -> [('role', 'user'), ('role', 'admin')]
```

三行讀懂：

- **`json.loads` 預設取尾** → `admin`。Python 標準庫、Node 的 `JSON.parse`、多數 JavaScript 引擎都取尾（後者覆蓋前者）。
- **用 `object_pairs_hook` 可以取首** → `user`。這不是 Python 的預設，但示範了「取首」這個行為是真實存在的——有些 Go 的 `encoding/json`（填入 struct 時）、某些串流式 parser、某些語言的實作就是取首或行為不定。
- **保留所有 pair** → `[('role','user'),('role','admin')]`。這是**偵測**的關鍵：只要你能拿到原始 pair 清單，就能發現「有重複鍵」這件事本身——下面偵測小節會用到。

Node 側實測確認它和 Python 預設同隊（取尾）：

```text
Node JSON.parse dup key -> {"role":"admin"}
```

所以 JSON 重複鍵的分歧，不是「隨便兩個 parser 就分歧」，而是**「取尾陣營」vs「取首／報錯陣營」的分裂**。危險組態是：授權檢查用取首的元件（讀到 `user`，判無害）、執行用取尾的元件（讀到 `admin`，以高權限動作）。這正是 [Ch 3](./03-parser-differential-theory.md)「分歧有方向性」——攻擊者要讓檢查側讀到安全值、執行側讀到危險值。影響等級：**授權繞過／權限提升**（視欄位語意）。

### 跨 runtime 的數值精度分歧：大整數在 JavaScript 掉位

JSON 重複鍵是「規格留白」。還有一條更安靜、連報錯都沒有的分歧：**數值精度**。JSON 的數字文法沒規定精度，於是「數字落地成什麼型別」由各 runtime 決定——JavaScript 一律用 IEEE 754 double，大整數會掉精度；Python 用任意精度 int，不掉。直接用 Node 與 Python 跑同一份 JSON：

> **新增範例的環境**：以下新程式在本機實測——Node.js v22.4.1、Python 3.13.12、PyYAML 6.0.5。章首既有輸出不動。

```javascript
// ch25_bigint.js
console.log("dup key  :", JSON.stringify(JSON.parse('{"role":"user","role":"admin"}')));
console.log("bigint id:", JSON.stringify(JSON.parse('{"id": 10000000000000001}')));
console.log("掉成偶數?:", JSON.parse('{"id": 10000000000000001}').id === 10000000000000000);
```

Node 真實輸出：

```text
dup key  : {"role":"admin"}
bigint id: {"id":10000000000000000}
掉成偶數?: true
```

Python 對照：

```text
bigint py : {'id': 10000000000000001}
```

同一份 `{"id": 10000000000000001}`：Node 讀成 `10000000000000000`（**尾數的 1 不見了**，因為超過 double 能精確表示的 2^53），Python 保留原值。把它接到安全：一個用大整數當使用者／物件 ID 的系統，若授權服務是 Node、資源服務是 Python（或反過來），`id=10000000000000001` 和 `id=10000000000000000` 在兩邊會指到不同（或相同）的紀錄——攻擊者用一個落在 double 精度邊界上的 ID，就能讓「檢查的那筆」和「操作的那筆」分家。這條分歧不報錯、不拋例外，靜得像沒發生，卻是跨語言微服務最難抓的一種 confusion。這也呼應進階小節的數值精度雷達。

## 底層機制：YAML 1.1 的隱式轉型——Norway 問題

YAML 的歧義來自它的**隱式型別判定（implicit typing）**：一個沒加引號的純量，YAML 要猜它是字串、布林、整數還是浮點。YAML 1.1 的規則特別寬，`y/yes/n/no/on/off/true/false`（各種大小寫）全被當布林。看實測：

```python
# ch25_json_yaml.py（節錄）
import yaml
y = '''
country_code: NO
feature_on: on
answer: no
version: 1.20
zip: 00123
'''
for k, v in yaml.safe_load(y).items():
    print(f"  {k:14} -> {v!r:14} (type {type(v).__name__})")
```

真實輸出：

```text
  country_code   -> False          (type bool)
  feature_on     -> True           (type bool)
  answer         -> False          (type bool)
  version        -> 1.2            (type float)
  zip            -> 83             (type int)
```

逐行看 YAML「替你猜型別」猜出了什麼：

- **`country_code: NO`** → `False`（bool）。這就是惡名昭彰的 **Norway 問題**：挪威的 ISO 國碼是 `NO`，YAML 1.1 把它讀成布林 false。你想傳字串「NO」，拿到的是 `False`。
- **`feature_on: on`** → `True`，**`answer: no`** → `False`：`on`／`off`／`yes`／`no` 全是布林。
- **`version: 1.20`** → `1.2`（float）：被當浮點，尾隨的 0 消失——若這是版本號字串，`"1.20"` 和 `"1.2"` 的差別就沒了。
- **`zip: 00123`** → `83`（int）：**前導零被當八進位**！`0o123` = 83。郵遞區號 `00123` 變成數字 83，型別和值都錯。

把這接到安全：一份 YAML 設定裡 `admin: no` 本意是「這不是 admin」（字串 "no"），某個嚴格 parser 讀成字串 `"no"`（非空字串，truthy，誤判成「是 admin」），某個 YAML 1.1 parser 讀成布林 `False`——同一行，兩個元件一個判 admin、一個判非 admin。型別混淆直接變成授權混淆。

### 還有一個更冷門的坑：sexagesimal（六十進位）

YAML 1.1 的隱式型別裡藏著一個現代人幾乎不會預期的格式——用冒號分隔的數字被當成**六十進位整數**（源自時間與角度的記法）：

```python
# ch25_sexagesimal.py
import yaml
print(repr(yaml.safe_load('port: 22:22')))   # 期望字串 "22:22"
print(repr(yaml.safe_load('v: 1:2:3')))       # 期望字串 "1:2:3"
```

真實輸出：

```text
{'port': 1342}
{'v': 3723}
```

`22:22` 被算成 `22 × 60 + 22 = 1342`，`1:2:3` 被算成 `1 × 3600 + 2 × 60 + 3 = 3723`。任何「用冒號分隔」的欄位——時間 `HH:MM`、版本範圍、MAC 位址片段、埠對應 `22:22`——沒加引號就可能被 YAML 偷偷換成一個整數。這比 Norway 問題更隱晦，因為受害字串看起來根本不像布林或數字。

### 修正一個常見的 YAML 迷思：`y`／`n` 單字母不是布林

很多清單（包括本章練習 2 要你自己跑的那些）把 `y`、`Y`、`n`、`N` 列進「YAML 會吞成布林」的字串。實測 PyYAML 的 `SafeLoader` 把它打臉：

```python
# ch25_boolenum.py
import yaml
for t in ['y','Y','yes','Yes','YES','no','No','on','off','true','n','N']:
    print(f"  {t:5} -> {yaml.safe_load(t)!r} ({type(yaml.safe_load(t)).__name__})")
```

真實輸出：

```text
  y     -> 'y' (str)
  Y     -> 'Y' (str)
  yes   -> True (bool)
  Yes   -> True (bool)
  YES   -> True (bool)
  no    -> False (bool)
  No    -> False (bool)
  on    -> True (bool)
  off   -> False (bool)
  true  -> True (bool)
  n     -> 'n' (str)
  N     -> 'N' (str)
```

PyYAML 吞成布林的是 `yes/Yes/YES`、`no/No/NO`、`on/off`（及大小寫變體）、`true/false`——但**單獨的 `y`／`n` 維持字串**。這條差異本身就是 [Ch 3](./03-parser-differential-theory.md) 的教訓：「哪些字串算布林」沒有跨實作標準，YAML 1.1 的原始規格（`y|n` 也算）和 PyYAML 的實作（不含單字母）就不一致。所以你列「要擋的布林字串」時，**不能照著規格背、要照著你實際用的那個庫實測**——換一個 YAML 庫（Ruby Psych、Go yaml.v3、JS js-yaml）這張清單就可能變，而那個變動差異正是跨服務分歧的來源。

### 同一份輸入，JSON 和 YAML 給不同型別

更直接的跨格式分歧——很多系統「同一份設定既能用 JSON 也能用 YAML 寫」：

```python
print("JSON :", json.loads('{"answer": "no", "version": "1.20"}'))
print("YAML :", yaml.safe_load('answer: no\nversion: 1.20'))
```

真實輸出：

```text
JSON : {'answer': 'no', 'version': '1.20'}
YAML : {'answer': False, 'version': 1.2}
```

JSON 老實保留字串 `"no"` 和 `"1.20"`；YAML 把它們轉成 `False` 和 `1.2`。如果一個服務用 JSON 讀設定、另一個用 YAML 讀「同樣意思」的設定，`answer` 一邊是字串一邊是布林——下游任何 `if answer == "no"` vs `if not answer` 的判斷就分岔。

### YAML 重複鍵：默默取尾，不報錯

```python
print(yaml.safe_load('role: user\nrole: admin'))
```

真實輸出：

```text
{'role': 'admin'}
```

PyYAML 對重複鍵**不報錯、默默取尾**。對照 [Ch 21](./21-xml-parsing-abyss.md) 實測的「XML 對重複屬性直接拒絕」——YAML 在這點比 XML 寬鬆，而寬鬆就是歧義的空間。

## 對比與取捨

| 格式／parser | 重複鍵 | 隱式型別轉換 | 註解 | 歧義面 |
|---|---|---|---|---|
| JSON（Python/Node 預設） | 取尾，不報錯 | 無（型別明確） | 無 | 重複鍵 |
| JSON（某些 Go/串流實作） | 取首或不定 | 無 | 無 | 重複鍵 + 跨實作分裂 |
| YAML 1.1（PyYAML `safe_load`） | 取尾，不報錯 | **多（Norway、八進位、浮點）** | 有 | 重複鍵 + 型別混淆 |
| YAML 1.2（部分實作） | 可能報錯 | 收斂（去掉 `no`→bool） | 有 | 較小，但仍有版本分裂 |
| 嚴格 parser（拒絕重複鍵） | **報錯** | 視格式 | — | 最小 |

讀這張表的重點：**JSON 的歧義面比 YAML 小得多（只有重複鍵），而 YAML 多出一整排隱式轉型的坑。** 若你能選，安全邊界上的資料交換用 JSON 優於 YAML；非用 YAML 不可時，優先用 YAML 1.2 行為的實作、全部欄位加引號、並對型別做 schema 驗證。版本分裂（YAML 1.1 vs 1.2）本身就是 [Ch 3](./03-parser-differential-theory.md) 的 spec drift 實例。

## 踩雷集錦

1. **錯誤直覺：「JSON 規格說鍵唯一，所以不會有重複鍵問題。」** 規格說「應該唯一」，但沒規定遇到重複時怎麼辦。parser 各自決定取首／取尾／報錯——規格留白就是歧義。你的輸入驗證必須自己擋重複鍵，不能靠格式保證。
2. **錯誤直覺：「YAML 就是縮排版的 JSON。」** YAML 1.1 的隱式轉型讓 `no`、`on`、`00123`、`1.20` 的語意和 JSON 完全不同。把 YAML 當 JSON 用，型別會在你背後被改。
3. **邊界情況：前導零 → 八進位。** `zip: 00123` 變成 83。任何「數字開頭可能有前導零」的欄位（郵遞區號、電話、版本、ID）在 YAML 裡都要加引號，否則值本身被改。
4. **效能／正確性陷阱：`version: 1.20` → `1.2`。** 浮點轉換吃掉尾隨零、也可能引入精度問題。版本號、金額、座標這類「字串才對」的值，在 YAML 裡務必加引號。
5. **安全問題：`yaml.load` vs `yaml.safe_load`。** PyYAML 的 `yaml.load`（舊版預設）能透過 `!!python/object` 標籤**實例化任意 Python 物件**——這是遠端代碼執行等級的洞，和 XXE 同屬「資料格式變程式」。永遠用 `safe_load`。本章所有實驗都用 `safe_load`。
6. **安全問題：大整數 ID 跨 runtime 掉精度，且不報錯。** `{"id": 10000000000000001}` 在 Node（double）變 `10000000000000000`、在 Python（任意精度 int）保留。授權服務與資源服務用不同語言時，一個落在 2^53 邊界上的 ID 能讓「檢查的那筆」和「操作的那筆」分家，全程無例外。安全關鍵 ID 用字串傳，別用 JSON number。
7. **邊界情況：冒號分隔被當六十進位。** `22:22`→`1342`、`1:2:3`→`3723`。時間、埠對應、版本範圍這類「含冒號」的值在 YAML 裡務必加引號，否則整個值被換成一個你認不出的整數。
8. **錯誤直覺：「照 YAML 規格背『會變布林的字串』清單就夠了。」** 實測 PyYAML `SafeLoader` 不把單字母 `y`／`n` 當布林，但規格說該當——你要擋的清單得照**實際用的那個庫**實測產生，而且換庫（Ruby/Go/JS）清單會變，那個變動就是跨服務分歧。

## 進階：再往深一層

JSON／YAML 的歧義還有幾條更深的線，列出來讓你在 audit 時有雷達：

- **Unicode 鍵的正規化**：`{"ê":1,"ê":2}`（一個是單一碼位 U+00EA，一個是 e + 組合附加符號）在「有做 NFC 正規化的 parser」眼裡是重複鍵、在「不正規化的」眼裡是兩個不同鍵。這把 [Ch 2](./02-encoding-normalization-history.md) 的正規化歧義接進了 JSON。
- **大小寫鍵**：多數 parser 區分大小寫，但下游若用大小寫不敏感的方式查（某些資料庫欄位、HTTP header 風格的處理），`{"Role":"user","role":"admin"}` 就又是一組「兩個鍵還是一個鍵」的分歧。
- **數值精度**：JSON 的數字沒規定精度，`{"id": 10000000000000001}` 在 JavaScript（double）會變成 `10000000000000000`（掉了 1），在 Python（任意精度 int）保留。授權用的大整數 ID 跨語言傳遞會悄悄變值。
- **YAML 的 merge key（`<<`）、anchor／alias（`&`/`*`）**：anchor 展開類似 XML 實體，能做出放大（YAML 的 billion laughs，叫 "billion laughs via anchors"）——又一條 DoS 線，和 [Ch 21](./21-xml-parsing-abyss.md) 同構。

```text
   JSON/YAML 的歧義雷達（audit 時逐條過）：
     重複鍵         取首 vs 取尾 vs 報錯
     Unicode 鍵     正規化 vs 不正規化 → 重複判定不同
     大小寫鍵       parser 區分、下游不區分
     數值精度       大整數在 double 掉精度
     YAML 隱式型別   no→false、00123→八進位、1.20→float
     YAML anchor     展開放大 → DoS
     yaml.load       !!python/object → 任意物件 = RCE
```

> 橫向對照：JSON 的數值精度歧義在 [`web_exploitation`](../web_exploitation/README.md) 的 API 安全、[`code_auditing`](../code_auditing/README.md) 的型別審計都會遇到；YAML 的 `!!python/object` 和 [Ch 21](./21-xml-parsing-abyss.md) 的外部實體一樣，是「反序列化把資料當程式」的家族成員。

## 動手練習

1. **做跨 runtime 的重複鍵差分。** 把 `{"role":"user","role":"admin"}` 同時餵給 Python `json`、Node `JSON.parse`、以及你手上任何其他語言的 JSON parser，記錄各自取首／取尾／報錯。畫出「分裂線」——誰和誰同隊。這是 [Ch 3](./03-parser-differential-theory.md) 多方差分在 JSON 上的落地。
2. **窮舉 YAML 的布林陷阱。** 把 `y, Y, yes, Yes, YES, no, No, on, off, true, True` 逐一用 `yaml.safe_load` 跑，記下哪些變布林、哪些維持字串。做出一張「YAML 1.1 會吞掉的字串」清單——這就是你之後設定檔 review 要擋的詞。
3. **重現八進位陷阱並修。** 用 `zip: 00123` 看它變成 83，再加引號 `zip: "00123"` 看它維持字串。確認「加引號」是 YAML 型別混淆的通用修補，並想想哪些欄位你一定要加引號。

## 偵測與修補

**偵測（差分 + 結構檢查）**：

- **差分測試**：對同一份 JSON／YAML，餵給系統裡所有會解析它的元件（或代表性 parser），比對解析結果。重複鍵取法不同、型別不同，都是警報。練習 D 的 `roundtrip_differ.py` 對 `{"role":"user","role":"admin"}` 會直接標「重複鍵 + 取首/取尾分歧」。
- **重複鍵偵測**：在信任邊界上，用「保留所有 pair」的方式解析（Python 的 `object_pairs_hook=list`、或串流式 parser），只要發現任何鍵出現多於一次就**拒絕**。不要默默接受後取一個——那就是把歧義放進系統。可跑的最小版：

```python
# ch25_reject_dup.py — 物件內重複鍵就拒收
import json
def reject_dup(blob):
    def hook(pairs):                  # 每個物件各呼叫一次，pairs 是「這一層」的鍵值對
        keys = [k for k, _ in pairs]
        dup = {k for k in keys if keys.count(k) > 1}
        if dup: raise ValueError(f"物件內重複鍵: {sorted(dup)}")
        return dict(pairs)
    return json.loads(blob, object_pairs_hook=hook) and "OK"
```

真實輸出：

```text
{"role":"user","role":"admin"} -> 拒收: 物件內重複鍵: ['role']
{"a":1,"b":{"a":2}}            -> OK
{"x":1,"y":2}                  -> OK
```

有一個**易錯的細節**值得記：`object_pairs_hook` 是**每個物件各呼叫一次**，收到的是「那一層」的鍵值對。所以重複判定要在單一 `pairs` 清單內做——若你用一個跨整份文件共享的 `seen` 集合，`{"a":1,"b":{"a":2}}` 會被誤判成重複（`a` 其實分屬兩個不同物件）。重複鍵的「範圍」是單一物件，偵測器的範圍也要對齊，否則就從「漏報」倒向「誤報」。
- **schema 驗證**：用 JSON Schema（或 YAML 的等價物）對輸入做嚴格驗證，釘死每個欄位的型別。`role` 必須是 enum 字串、`zip` 必須是 pattern 字串——schema 把 YAML 的隱式轉型和型別混淆擋在門外。
- **掃 `yaml.load`／危險 parser 設定**：在 code audit（[Ch 38](./38-confusion-in-code-audit.md)）裡 grep `yaml.load(`（沒有 `Loader=SafeLoader`）、各語言的不安全反序列化入口。這和 [Ch 21](./21-xml-parsing-abyss.md) 掃 XML parser 設定是同一套方法。

**修補（嚴格、統一、明確型別）**：

- **嚴格 parser、拒絕重複鍵**：選用（或設定成）遇到重複鍵就報錯的 parser。能報錯就別取一個——讓歧義在門口就被擋下。
- **一律 `yaml.safe_load`**：絕不用 `yaml.load` 的任意物件實例化。這是 YAML 的頭號修補。
- **YAML 欄位加引號 + 用 1.2 行為**：所有可能被隱式轉型誤讀的欄位（國碼、郵遞區號、版本、布林字面）加引號；優先用 YAML 1.2 行為的實作，去掉 `no`→bool 這類 1.1 坑。
- **跨服務統一 parser**：微服務之間傳 JSON／YAML 時，確保所有服務用**同一個 parser、同一組設定**解析。重複鍵取法、型別轉換要一致——否則一個 `role` 欄位在兩個服務讀成兩個值。這是本章最重要的架構級修補，呼應 [Ch 39](./39-defense-strict-parsing.md) 的「單一真相來源」。
- **授權欄位先正規化再比對**：Unicode 鍵做 NFC、大小寫統一、型別明確轉換後，再拿去做授權決策——把 [Ch 2](./02-encoding-normalization-history.md) 的正規化紀律用在 JSON 鍵上。

## 本章重點整理

- JSON／YAML 文法簡單，但歧義不少，根源是「規格留白」（重複鍵）與「過度貼心的隱式轉型」（YAML）。
- JSON 重複鍵：Python/Node 預設取尾；某些實作取首／報錯。分裂線是「取尾陣營 vs 取首/報錯陣營」，攻擊者讓檢查側與執行側分到不同隊。
- YAML 1.1 隱式轉型實測：`NO`→`False`、`on`→`True`、`1.20`→`1.2`、`00123`→`83`（八進位）、`22:22`→`1342`（六十進位）。型別混淆直接變授權混淆。
- 跨 runtime 數值精度實測：`{"id": 10000000000000001}` 在 Node 掉成 `...000`、在 Python 保留——不報錯的靜默分歧，大整數 ID 跨語言傳遞要用字串。
- JSON 比 YAML 歧義面小得多；YAML 的 `yaml.load` 還能做到任意物件實例化（RCE 級），永遠用 `safe_load`。
- 影響等級：授權繞過／權限提升（欄位被不同元件讀成不同值）；YAML 不安全反序列化＝RCE；anchor 放大＝DoS。
- 修補核心：拒絕重複鍵、schema 驗證、`safe_load`、YAML 欄位加引號、跨服務統一 parser。

## 自我檢核

- [ ] 能解釋為什麼「JSON 規格說鍵唯一」擋不住重複鍵歧義。
- [ ] 能說出 JSON 重複鍵的「分裂線」以及攻擊者如何利用它。
- [ ] 能舉出至少三個 YAML 1.1 隱式轉型的坑，並說明各自的修補。
- [ ] 能解釋 `yaml.load` 和 `yaml.safe_load` 的差別，以及為什麼前者是 RCE 級風險。
- [ ] 能設計一個重複鍵偵測（保留所有 pair、發現重複就拒絕），並說明為什麼判定範圍要對齊「單一物件」。
- [ ] 能解釋大整數 ID 在 JavaScript 掉精度的原因（2^53／double），以及為什麼它是跨語言微服務最難抓的分歧。
- [ ] 能說明「跨服務統一 parser」為什麼是這類歧義最重要的架構級修補。

## 延伸閱讀

### 部落格 / 研究

- **[An Exploration of JSON Interoperability Vulnerabilities](https://bishopfox.com/blog/json-interoperability-vulnerabilities)** — Jake Miller（Bishop Fox，2020）
  - **這篇說什麼**：系統整理各語言 JSON parser 對重複鍵、數值、轉義、截斷的分歧，並示範「兩個服務讀同一份 JSON 讀出不同值」如何變成授權繞過——本章 JSON 半部的研究級版本。
  - **讀哪裡**：重複鍵（duplicate keys）與 key collision 幾節，對照本章的取首/取尾實測；它的對照表就是你差分測試想撞出的東西。
  - **為什麼值得讀**：把「JSON interoperability」當成一級攻擊面的奠基文，偵測小節的差分思路直接源自它。

- **[The yaml document from hell](https://ruudvanasseldonk.com/2023/01/11/the-yaml-document-from-hell)** — Ruud van Asseldonk（2023）
  - **這篇說什麼**：用一份刻意踩雷的 YAML 文件，逐條展示 Norway 問題、八進位、浮點、型別混淆、版本分裂——本章 YAML 半部的完整版。
  - **讀哪裡**：整篇都短且值得；特別是 `no`/`NO` 與 sexagesimal（六十進位）那幾段。
  - **為什麼值得讀**：它把「YAML 替你猜型別」的每一種猜法都攤開，是你做 YAML 設定 review 的檢查清單來源。

### 官方文件 / Spec

- **[RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259)**
  - **讀哪裡**：Section 4（Objects）那句「names SHOULD be unique」與其後的說明——規格留白的原文就在這裡。
  - **和本章的關聯**：解釋了為什麼重複鍵行為是 implementation-defined，也是「別靠格式保證唯一」的依據。

- **[YAML 1.2.2 Specification](https://yaml.org/spec/1.2.2/)** 與 **[YAML 1.1 Core schema](https://yaml.org/type/bool.html)**
  - **讀哪裡**：對照 1.1 的 bool 型別定義（含 `yes/no/on/off`）與 1.2 的收斂——版本分裂的規格依據。
  - **注意**：你用的庫實作的是哪一版，決定了 `no` 會不會變 `false`；務必查清楚。

### 書籍 / 工具

- **[JSON Schema（官方網站與規格）](https://json-schema.org/)**
  - **這個的定位**：修補小節「schema 驗證」的工具。看它怎麼釘死型別、enum、pattern——把 YAML 隱式轉型和 JSON 型別混淆擋在門外的標準做法。
  - **讀哪裡**：Getting Started + type／enum／pattern 關鍵字；對應本章授權欄位的驗證需求。

Part 4 的素材到此備齊：XML 的實體、C14N、XSW、parser differential，加上 JSON／YAML 的重複鍵與型別混淆。接下來的練習 D 把這些全接起來——你要親手寫一個 round-trip 差分器，對 XML／JSON 餵測試向量給多個 parser，自動標出 signature-wrapping 前兆與重複鍵風險。

→ [練習 D：XML／JSON round-trip 差分](./practice-d-xml-json-roundtrip.md)
