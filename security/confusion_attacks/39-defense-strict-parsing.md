# Ch 39 — 防禦：單一真相來源與嚴格解析

> **目標**：把全課每一章收尾的零散防禦建議，收束成一份可操作的總綱——單一真相來源（single source of truth）、嚴格解析（拒絕歧義、fail closed）、normalize 後再驗證且驗證與使用同一份正規化結果、邊界最小化、一個輸入只用一個權威 parser。每條配正例／反例 code，並用一個實跑的 demo 證明「同一個 payload，在不同防禦原則下的命運」。這是全課防禦原則的總綱。

> **環境**：Python 3.13 + Node.js，實測於 Windows 11 / CP950。本章 demo 針對一個自架的玩具函式，示範防禦原則怎麼讓同一個歧義輸入從「中招」變「擋下」。

## 為什麼需要這個？

前面三十八章，你看了編碼、欄位、URL、XML、HTML、桌面層各式各樣的 confusion，每一章結尾都給了「這個該怎麼修」。但那些修法散落各處，而且很多是「針對那個洞的局部補丁」——補丁式防禦正是 confusion 最愛的循環：補一個繞一個（DOMPurify 繞過史，[Ch 30](./30-dompurify-bypass-defense.md)）。

這一章要做的，是從那幾十個局部補丁裡**抽出共通的少數幾條原則**。因為 confusion 的成因其實只有一個——「同一份 bytes，兩個元件理解不同」——所以根治它的原則也必然收斂。學會這幾條，你不只能修你看過的洞，還能在設計階段就讓新的 confusion 長不出來。這是從「見招拆招」升級到「讓招式無處著力」。

[Ch 4](./04-attacker-mental-model.md) 教你用資料流圖找錯位；這一章教你用同一張圖**消除**錯位——把攻擊者要的那條縫，從架構上焊死。

## 先建立直覺

所有防禦原則，可以濃縮成一句話：**讓「做決定時理解的東西」和「實際生效的東西」是同一個，不給它們之間留任何縫。**

回到 [Ch 4](./04-attacker-mental-model.md) 的河流比喻——葉子、水閘、檢查哨。confusion 的洞是「檢查哨看到的顏色」和「執行時的顏色」之間夾了沒算進去的水閘。防禦就是把這條縫焊死的幾種具體焊法：

```text
   攻擊面（有縫）                      防禦（焊死縫）
   ───────────                        ─────────
   檢查哨 ─▶【水閘】─▶ 執行           【水閘】─▶ 檢查哨 ─▶ 執行
   驗證看紅、執行變綠（圖樣 A）         先轉換到底，再驗證，驗完就用那份 ← 原則 3

   輸入 ─┬▶ parserA ─▶ 驗證            輸入 ─▶ 唯一 parser ─▶ 結構化物件
         └▶ parserB ─▶ 執行                              ├▶ 驗證（讀物件）
   兩條路各讀一次（圖樣 B）                               └▶ 執行（讀物件）← 原則 1、5

   什麼都想接、想猜                    拒絕歧義、fail closed ← 原則 2
```

五條原則其實是三種焊法：把水閘搬到檢查哨前（順序）、讓所有人讀同一份解析結果（單一真相）、對猜不準的乾脆拒絕（嚴格）。記住這個畫面，下面五條就不是零散的 checklist，而是同一件事的五個切面。

## 原則 1：單一真相來源（single source of truth）

**一份輸入，進系統時解析一次，解析成結構化物件，之後全程傳那個物件，不再傳原始字串、不再重新解析。** 這是最根本的一條——confusion 的前提是「同一份 bytes 被解析兩次且結果不同」，只要全系統只解析一次，前提就不成立。

用一個實跑的 demo 證明。payload 是 `http://169.254.169.254\@cdn.example.com/latest/meta-data/`——這個 URL 在 urllib 下 host 是 `cdn.example.com`（白名單內），在 WHATWG 下 host 是 `169.254.169.254`（雲端 metadata）。

反例（違反原則 1：驗證用 urllib 解一次，執行時把**原始字串**再交給另一個 client 解一次）：

```python
def unsafe(url):
    host = urlsplit(url).hostname          # 驗證看到的 host
    if host not in ALLOW:
        return ("blocked", host)
    real = whatwg_host(url)                # 執行端用原始字串重新解析 → 連到別臺
    return ("fetch", f"驗證看到 {host!r}，實際連到 {real!r}")
```

正例（遵守原則 1：只解析一次，之後所有動作都用這個**解析結果**，重建一個無歧義的 URL 交給 client，而非回傳原始字串）：

```python
def safe(url):
    parts = urlsplit(url)                  # 唯一一次解析
    host = parts.hostname
    if host not in ALLOW:
        return ("blocked", host)
    rebuilt = f"{parts.scheme}://{host}{parts.path or '/'}"   # 用解析結果重建，不傳原字串
    return ("fetch", f"連到重建後的 {rebuilt!r}（host 與驗證同一份）")
```

兩者對同一個 payload 的真實輸出：

```text
payload: 'http://169.254.169.254\\@cdn.example.com/latest/meta-data/'

反例 unsafe   -> ('fetch', "驗證看到 'cdn.example.com'，實際連到 '169.254.169.254'")
正例 safe     -> ('fetch', "連到重建後的 'http://cdn.example.com/latest/meta-data/'（host 與驗證同一份）")
```

反例活生生示範了 confusion：驗證看到 `cdn.example.com`（放行），實際連到 `169.254.169.254`。正例則因為「連線用的 URL 是從驗證過的 `host` **重建**出來的」，執行端根本沒機會重新解析原始字串——驗證看到什麼，就連到什麼。**關鍵不是『解析得多正確』，是『只解析一次、之後傳結構不傳字串』。** 這一條做到，本課一半的洞當場消失。

## 原則 2：嚴格解析、拒絕歧義、fail closed

**遇到模稜兩可的輸入，拒絕，不要猜。** 這是 Postel's law（[Ch 3](./03-parser-differential-theory.md)）的反面——寬容接受正是分歧的溫床，安全邊界上要反著做：寧可錯殺一個合法的怪輸入，也不要放一個會被下游猜成別的東西的歧義輸入。

接續上面的 demo，加一個嚴格驗證：偵測到歧義字元直接拒絕。

```python
AMBIGUOUS = set("\\\t\r\n ")               # 反斜線、控制字元、空白——歷史上愛分歧的
def strict_validate(url):
    if any(c in AMBIGUOUS for c in url):
        raise ValueError("fail-closed：URL 含歧義字元，拒絕而非猜測")
    return urlsplit(url).hostname
```

真實輸出：

```text
正例 strict   -> 拒絕: fail-closed：URL 含歧義字元，拒絕而非猜測
正例 strict(正常 URL) -> cdn.example.com
```

歧義 payload 直接被拒（連解析都不必），正常 URL 照常通過。這就是 **fail closed**：不確定時倒向「拒絕」而非「放行」。對照 fail open（出錯或不確定時放行）——那是 confusion 最愛的預設，因為攻擊者只要把輸入做得夠怪、怪到某個元件「不確定」，fail open 就幫他放行了。

fail closed 的三個具體動作：**(1)** 白名單而非黑名單（黑名單永遠列不全歧義字元）；**(2)** 歧義即拒絕（`\`、控制字元、混合編碼……寧殺勿縱）；**(3)** 解析失敗即拒絕，不要「盡力猜一個」。[Ch 23](./23-xml-signature-wrapping.md) 的 XML 簽章、[Ch 24](./24-saml-parser-differential.md) 的 SAML，根治法都是這條：拒絕有歧義結構的文件，而不是「挑一個 parser 的解讀當準」。

### 原則 2 的落地：各格式的嚴格解析設定對照

「fail closed」在每種格式都有具體開關。多數解析器**預設寬容**（Postel's law 的實作慣性），嚴格模式要你主動打開。一張對照表，每條都是「把預設的寬容關掉」：

```text
   格式/語言          預設（寬容，分歧溫床）          嚴格設定（fail closed）
   ─────────          ────────────────────          ──────────────────
   JSON / Python      重複鍵靜默取最後一個            object_pairs_hook 偵測重複鍵即拒
   JSON / Node        重複鍵靜默取最後一個            解析後用 schema 驗，或專用嚴格 parser
   XML / Python       解析外部實體、DTD（XXE）        defusedxml，或關閉 entity/DTD 解析
   YAML / PyYAML      yaml.load 可建構任意 Python 物件  yaml.safe_load（只認基本型別）
   URL / 多實作        各自寬容吃 \ @ 控制字元         解析後重建 + 歧義即拒（原則 1＋2）
   HTTP / proxy       寬容吃畸形 header/chunk          拒收歧義請求、前端規範化（Ch19）
```

挑 JSON 的重複鍵實跑一次，看「寬容 vs 嚴格」在同一份輸入上的不同命運。payload 是 `{"role": "user", "role": "admin"}`——一個元件若取 `user`、另一個取 `admin`，就是授權 confusion。反例（預設）與正例（Python 用 `object_pairs_hook` fail-closed）並列的真實輸出：

```text
=== python ===
反例 預設 json.loads     -> {'role': 'admin'} （靜默取最後一個，不報錯）
正例 嚴格 object_pairs_hook -> 拒絕: fail-closed：重複鍵 'role'，拒絕而非猜測
正例 嚴格(正常文件)      -> {'role': 'user'}
=== node ===
Node JSON.parse 預設    -> {"role":"admin"} （靜默取最後一個）
Node reviver 能否看到重複鍵 -> false （reviver 收到的已是去重後結果，擋不住）
```

產生正例的嚴格 hook：

```python
def reject_dup(pairs):                      # json.loads(doc, object_pairs_hook=reject_dup)
    seen = set()
    for k, _ in pairs:
        if k in seen:
            raise ValueError(f"fail-closed：重複鍵 {k!r}，拒絕而非猜測")
        seen.add(k)
    return dict(pairs)
```

四件事值得記住：**(1)** Python 和 Node 的 `JSON.parse` 在這個 payload 上**剛好都取最後一個**——所以這兩者之間不分歧，但危險不在它們之間，而在「鏈上任何一個取第一個的元件」（歷史上確有 parser 取第一個）；只要鏈上兩個元件取法不同，`user`/`admin` 就分裂。**(2)** 預設行為是**靜默**——不報錯，你根本不知道文件有重複鍵，這正是 fail open。**(3)** Node 的 `reviver` 看不到重複鍵（它收到的已是去重後的物件），印證嚴格解析必須在「解析當下／專用 parser」做，事後補救補不回來——這也呼應原則 3「轉換做一次、結果用到底」：解析器一旦把重複鍵壓成一個，資訊就永久丟失了。**(4)** 更通用的機制是**schema 驗證**（JSON Schema、Pydantic、protobuf…）：schema 不只限制型別，嚴格模式下還能拒絕未知欄位、拒絕重複鍵、拒絕型別脅迫（coercion），把「這份文件長什麼樣才算合法」釘死成一份規格——這是把原則 2 從「逐個字元挑歧義」升級成「整份結構一次驗」，對複雜輸入遠比手寫檢查可靠。

這張表和原則 1 的「單一真相」互補：原則 1 要你別解析兩次，但如果非得讓多個元件各自解析（分散式、跨語言），**至少把每個解析器都切到嚴格模式**，讓它們對歧義輸入的反應一致地是「拒絕」，而不是各自猜一個不同答案。統一的「拒絕」遠比各異的「猜測」安全。

真正的敵人不是「寬容」本身，是「**靜默**的寬容」。上面 JSON 的例子裡，兩個 runtime 吃下重複鍵、各取一個、**一聲不吭**——你連「這份文件有歧義」都不知道，自然談不上防。嚴格模式的第一個價值其實不是「拒絕」，是「**把歧義變成可見的訊號**」：一旦解析器對重複鍵拋例外，這份歧義輸入就從「悄悄被不同元件解成不同意思」變成「在入口就被攔下並記錄」。這也是為什麼嚴格解析和 [Ch 36](./36-systematic-differential-testing.md) 的差分偵測是一體兩面——嚴格解析讓歧義在**單一元件內**就現形並拒絕，差分偵測讓歧義在**元件之間**現形並告警，兩者都在對抗同一件事：歧義輸入被系統默默接受、然後被不同元件理解成不同東西。你把能切嚴格的都切嚴格，剩下切不動的（上游 CDN、第三方 proxy）才交給差分偵測盯著。

## 原則 3：normalize 後再驗證，且驗證與使用同一份正規化結果

**正規化要在驗證之前做到底，而且驗證和後續使用必須讀同一份正規化後的結果。** 這一條直接根治 [Ch 4](./04-attacker-mental-model.md) 的時間錯位（圖樣 A）與雙重編碼。

反例（原則 3 違反，就是 [Ch 38](./38-confusion-in-code-audit.md) 樣態 3）：

```python
def unsafe_path(p):
    if ".." in p:                          # 先驗證
        raise ValueError("traversal")
    return os.path.normpath(p)             # 後正規化 —— normalize 之後才可能摺出 ..
```

正例：

```python
def safe_path(p):
    norm = os.path.normpath(p)             # 先正規化到底
    if ".." in norm.split(os.sep):         # 再對「正規化後的結果」驗證
        raise ValueError("traversal")
    return norm                            # 回傳、且後續就用這個 norm —— 驗證與使用同一份
```

兩個重點，缺一不可：**順序**（normalize 在 validate 之前）和**同一份**（validate 和後續使用讀的是同一個 `norm`，不是各自再 normalize 一次）。只做對順序、卻在使用時又重新 normalize 一次，等於把原則 1 的縫又開回來。這也是為什麼原則 3 要和原則 1 綁在一起讀——它們是同一件事在「轉換」維度上的兩個說法：**轉換做一次、結果用到底。**

雙重編碼（[Ch 4](./04-attacker-mental-model.md) 進階的 `%252e`）是這一條的經典反例：驗證 decode 一次看起來乾淨、執行 decode 兩次現出 `../`。根治法是「decode 到不動點（反覆 decode 到不再改變）後再驗證，且之後不再 decode」——把「轉換做到底」貫徹到編碼層。

## 原則 4：邊界最小化

**把會做信任決策的地方和會做轉換的地方，數量壓到最少、距離拉到最近。** confusion 需要「轉換點」和「信任決策點」錯開；轉換點越多、信任邊界越多、它們之間的路徑越長，錯開的機會就越多。反過來，把它們壓少壓近，攻擊面就小。

具體做法：

- **入口集中解析**：所有外部輸入在系統邊界的**同一個地方**解析成結構化物件（配合原則 1）。不要讓 URL 在 controller 解一次、service 解一次、ORM 解一次。
- **減少轉換層**：每多一個 normalize/decode/轉碼，就是多一個轉換點。能不轉就不轉；必須轉就集中在入口一次轉完。
- **信任決策靠近使用**：授權檢查盡量貼著真正動作的那行，中間不要再夾轉換（圖樣 A 的距離=0）。

邊界最小化是「架構層」的防禦——它不修任何單一洞，而是讓整張資料流圖**沒有縫可開**。[Ch 4](./04-attacker-mental-model.md) 的「數有幾個 parser」在防禦端的對應就是這條：審計時數到的 parser 數、轉換點數，就是你要壓低的指標。一個 URL 從入口到使用被解析 1 次（理想）vs 4 次（危險），差的就是三個潛在錯位。

## 原則 5：一個輸入只用一個權威 parser

**同一份輸入，全系統指定唯一一個「權威」parser，所有元件都用它的解析結果，禁止任何元件自己再解一次。** 這是原則 1 在「實作選擇」上的落地——原則 1 說「解析一次」，這條說「而且是**哪一個**來解」。

為什麼光有原則 1 不夠、還要這一條？因為「解析一次」在分散式系統裡很難自然成立——前端 proxy、後端 app、CDN 各是一個進程，天然會各解各的（request smuggling，[Ch 19](./19-request-smuggling-as-differential.md)）。這條的意思是：**明確指定一個權威**，其他元件要嘛信它的結果、要嘛就別碰這個輸入。

落地手法：

- **解析結果隨資料傳遞**：入口 parser 把 URL/路徑/請求解析成結構，下游拿結構，不拿原始 bytes（和原則 1 同一招，強調「下游不得重新解析」）。
- **統一 library 與版本**：若多個元件非得各自解析（無法共享結構），至少強制它們用**同一個 library、同一個版本、同一組設定**——消除「版本分裂」「規格分裂」這個分歧來源（[Ch 3](./03-parser-differential-theory.md)）。
- **規範化代理**：在邊界放一個「規範化層」，把所有輸入收斂成無歧義形式後才放進系統，下游只看規範化後的（request smuggling 的主流緩解就是這招——前端把請求規範化後才轉給後端）。

這五條原則不是五選一，是一套疊起來的縱深：**原則 1、5 消除「解析兩次且不同」、原則 3 消除「轉換前後不一致」、原則 2 消除「歧義輸入被猜」、原則 4 從架構層讓前四條更容易做到。** 一個系統把這五條都做到，confusion 就沒有立足點。

## 五原則速查：反例 vs 正例一行對照

把五條壓成一張 code review 時能掃一眼的對照表（每條左錯右對）：

```text
   原則   反例（會中）                          正例（根治）
   ────   ──────────                          ──────────
   1      驗證 urlsplit(u)、連線 get(u)         解析一次 → 用結果重建 → 連線用重建值
   2      if bad in u: reject（黑名單）          if u not in allowlist or has_ambiguous(u): reject
   3      if '..' in p: ...; normpath(p)        n=normpath(p); if '..' in n.split(sep): ...；之後用 n
   4      controller/service/orm 各 parse 一次   入口 parse 一次 → 下游傳結構化物件
   5      前端後端各自用不同 URL library        指定權威 parser；或邊界規範化後才放行
```

這張表的用法：review 時看到左欄任一個樣態，就知道對應的右欄該長怎樣。它也是 [Ch 38](./38-confusion-in-code-audit.md) 審計 checklist 的「修補建議」欄位——撈到反例，照右欄給修法。

## 對比與取捨

| 防禦原則 | 消除哪種錯位 | 成本 | 常見阻力 |
|---|---|---|---|
| 1 單一真相來源 | 空間錯位（兩路各讀一次） | 中（要重構傳遞結構） | 「反正解析結果一樣」的僥倖 |
| 2 嚴格解析 / fail closed | 容錯分歧（歧義被猜） | 低（但會拒掉一些合法怪輸入） | 「會不會誤殺使用者？」 |
| 3 normalize 後驗證 + 同一份 | 時間錯位、雙重編碼 | 低 | 不知道「同一份」也是要件 |
| 4 邊界最小化 | 從架構層減少錯位機會 | 高（架構層） | 既有系統難重構 |
| 5 單一權威 parser | 空間錯位、版本/規格分裂 | 中高（分散式難） | 多元件天然各解各的 |

讀表重點：**原則 2、3 最便宜、該立刻做**（改驗證邏輯而已）；**原則 1、5 最根本但要重構**（值得在新設計或大改版時納入）；**原則 4 是架構原則**，影響前四條的難易。取捨的真相是：越根本的原則成本越高，但一次做對能讓一整類洞消失，比事後補一百個補丁划算——這也是為什麼 confusion 要「在設計階段防」而非「上線後修」。

## 踩雷集錦

1. **錯誤直覺：「驗證寫得夠嚴就安全了。」** 正確認識：再嚴的驗證，只要「驗證看到的值」和「執行用的值」不是同一個（違反原則 1），就能被繞。本章反例的驗證邏輯完全正確（`host not in ALLOW`），還是中招——因為執行端重新解析了原始字串。防禦的核心是「同一份」，不是「驗證多嚴」。

2. **錯誤直覺：「fail open 比較不會擋到正常使用者，對體驗好。」** 正確認識：fail open（不確定就放行）是 confusion 最愛的預設——攻擊者只要把輸入做得怪到讓某元件「不確定」，就被放行。安全邊界必須 fail closed；體驗問題用「清楚的錯誤訊息 + 明確的合法格式」解，不是用放寬來解。

3. **錯誤直覺：「normalize 後驗證就夠了，順序對就行。」** 正確認識：順序對、但使用時又重新 normalize 一次（讀的不是驗證過的那份），縫又開回來了。原則 3 有**兩個**要件：順序對 + 驗證和使用讀同一份。只記住順序是半套。

4. **錯誤直覺：「黑名單把危險字元列一列就好。」** 正確認識：黑名單永遠列不全（全形、best-fit、各種編碼變體、你沒想到的 Unicode 等價字……本課 Part 1 整個就在示範這個）。要白名單（只允許已知安全的）+ 歧義即拒。黑名單是 fail open 的變裝。

5. **錯誤直覺：「用最新、最有名的 library 就不會有 confusion。」** 正確認識：confusion 是「兩個元件的規格不一致」，不是「library 有 bug」。兩個都最新、都正確的 library（urllib 遵 RFC、node 遵 WHATWG）照樣分歧。原則 5 要的是「全系統用**同一個**」，不是「用**最好的**」——統一比先進重要。

## 進階：再往深一層

**把防禦原則寫成架構約束，而不是靠人自律。** 「只解析一次」若只是一條團隊默契，遲早有人在某個 service 又 `urlsplit` 了一次。真正的縱深是把它變成**型別層的約束**：讓「已驗證的 URL」是一個不同的型別（例如 `ValidatedUrl`），下游函式只接受這個型別、不接受裸字串：

```python
class ValidatedUrl:
    """唯一一次解析 + 驗證都在建構子裡完成；之後全系統只傳這個型別。"""
    __slots__ = ("host", "scheme", "path")
    def __init__(self, raw: str):
        if any(c in "\\\t\r\n " for c in raw):       # 原則2：歧義即拒
            raise ValueError("ambiguous url")
        p = urlsplit(raw)                             # 原則1：唯一一次解析
        if p.hostname not in ALLOW:
            raise ValueError("host not allowed")
        self.host, self.scheme, self.path = p.hostname, p.scheme, p.path or "/"
    def rebuilt(self) -> str:                         # 下游只拿重建值，拿不到原始字串
        return f"{self.scheme}://{self.host}{self.path}"

def fetch(u: ValidatedUrl):                           # 型別簽章只收 ValidatedUrl
    return http_get(u.rebuilt())                      # 傳裸 str 進來會型別檢查失敗
```

`fetch` 的簽章只接受 `ValidatedUrl`，於是「某個 service 又拿原始字串 `urlsplit` 一次再連線」這種寫法根本過不了型別檢查——把原則 1 從「請大家小心」變成「做不到就過不了」。這是 [Ch 38](./38-confusion-in-code-audit.md) 審計與本章防禦的交會點：好的型別設計讓錯誤樣態根本寫不出來，reviewer 也不必每次盯「有沒有人又多解析了一次」。

**接受「不可能全消」，用縱深與偵測補。** 分散式系統裡原則 5 常無法徹底（你控制不了上游 CDN 用哪個 URL parser）。這時務實的做法是縱深：邊界放規範化層（把輸入收斂成無歧義形式）+ 執行期跑 [Ch 36](./36-systematic-differential-testing.md) 的差分偵測（監控「我的驗證 parser 和實際生效的行為是否分歧」）+ [blue_team_dfir](../blue_team_dfir/README.md) 的日誌偵測（同一請求在不同元件的 host/path 紀錄不一致就告警）。防禦不是「一條原則焊死所有縫」，是「焊死能焊的 + 持續監控焊不死的」。

> 橫向對照：[web_exploitation](../web_exploitation/README.md) 的 request smuggling 緩解（前端規範化、HTTP/2 end-to-end、連線不重用）逐條對應本章原則——規範化=原則 3+5，連線不重用=邊界最小化(原則 4)。把那門課的緩解清單拿來對照本章五原則，你會發現它們是同一套原則在 HTTP 這個 domain 的具體化。防禦原則的通用性，正是本課「學框架不學 payload」在防禦端的回報。

## 動手練習

1. **跑穿三種命運。** 自己實作本章的 `unsafe`／`safe`／`strict_validate`，用 `http://169.254.169.254\@cdn.example.com/` 跑出三種結果，親眼看到同一個 payload 在違反/遵守原則 1、遵守原則 2 下的不同命運。

2. **把「同一份」要件拆掉看它壞。** 在 `safe_path`（原則 3 正例）裡，故意讓回傳值和驗證值不一致（驗證 `normpath(p)`、回傳 `p`），再餵一個雙重編碼或含 `..` 的路徑，看縫怎麼開回來。這驗證你理解「順序對」只是半套。

3. **用型別把原則 1 焊死。** 定義一個 `ValidatedUrl` 類別（建構子裡做唯一一次解析+驗證），改寫 `fetch` 讓它只接受 `ValidatedUrl`、不接受 `str`。確認「傳原始字串進去」會失敗。這是把原則 1 從自律變成約束。

4. **替一個你寫過的驗證改成 fail closed。** 找一段你或同事寫過的「黑名單 + 盡力解析」驗證，改寫成「白名單 + 歧義即拒 + 解析失敗即拒」。列出改寫後會「誤殺」哪些合法怪輸入，並為每一個設計一句清楚的錯誤訊息——這是 fail closed 的體驗配套。

5. **數並壓低 parser 數。** 挑一個你讀得到的功能，數某個使用者輸入從入口到使用被解析幾次（[Ch 38](./38-confusion-in-code-audit.md) 的指標），設計一個「入口解析一次、下游傳結構」的重構，把次數壓到 1。寫三行說明重構消除了哪個潛在錯位。

6. **把一種格式切到嚴格模式並實測。** 從對照表挑一條你專案真的用到的（JSON 重複鍵、YAML `safe_load`、XML 關實體任一），寫一段「預設 vs 嚴格」的對照腳本，餵一個歧義文件跑出兩種命運的真實輸出。重點不是記得哪個開關，是**親眼看到預設是靜默放行**——這一眼會讓你以後不敢再信任何 parser 的預設值。

## 本章重點整理

- 所有防禦原則濃縮成一句：讓「做決定時理解的」和「實際生效的」是同一個，不留縫。
- 原則 1 單一真相來源：解析一次、傳結構不傳字串。本課一半的洞因此消失（實測：safe 版連到的 host 與驗證同一份）。
- 原則 2 嚴格解析 / fail closed：歧義即拒、白名單、解析失敗即拒；fail open 是 confusion 的最愛。落地是逐格式的嚴格開關（JSON `object_pairs_hook`、YAML `safe_load`、XML 關實體…），解析器多半預設寬容且**靜默**放行（實測 JSON 重複鍵 Python/Node 都靜默取最後一個），嚴格模式要主動打開；非得多元件各解時，統一「拒絕」比各異「猜測」安全。
- 原則 3 normalize 後驗證 + 同一份：兩個要件缺一不可——順序對、且驗證與使用讀同一份正規化結果（治時間錯位與雙重編碼）。
- 原則 4 邊界最小化：壓少轉換點與信任決策點、拉近距離，從架構層讓錯位無處發生。
- 原則 5 一個輸入一個權威 parser：明確指定權威、下游信其結果或別碰；非得各解就統一 library/版本/設定。
- 五原則是縱深不是五選一；越根本成本越高，但一次做對讓一整類洞消失——所以要在設計階段防。進階用型別把原則焊成約束，用差分偵測補焊不死的縫。

## 自我檢核

- [ ] 能用「不留縫」一句話串起五條原則，並說出它們分別焊死哪種錯位。
- [ ] 能解釋為什麼「驗證寫得再嚴」擋不住違反原則 1 的洞（本章反例驗證完全正確仍中招）。
- [ ] 能說清楚原則 3 的兩個要件，並示範「只做對順序」為什麼仍會漏。
- [ ] 能分辨 fail open 與 fail closed，並說出為什麼安全邊界必須 fail closed。
- [ ] 能說出至少三種格式（JSON/XML/YAML…）把「寬容預設」切到「嚴格 fail closed」的具體開關，並解釋為什麼「統一拒絕」比「各自猜測」安全。
- [ ] 能解釋原則 1 與原則 5 的差別（解析一次 vs 指定哪個來解）與它們為何要一起用。
- [ ] 能把一條防禦原則從「團隊自律」升級成「型別/架構約束」。
- [ ] 能說明分散式系統裡原則 5 難以徹底時的縱深做法（規範化層 + 差分偵測 + 日誌告警）。

## 延伸閱讀

### 官方文件 / 方法論

- **[OWASP Cheat Sheet: Input Validation / Canonicalization](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)**
  - **讀哪裡**：canonicalize-before-validate 與 allowlist 兩節——本章原則 2、3 的標準論述。
  - **和本章的關聯**：給你一套措辭標準，寫 code review 意見或安全規範時可直接引用。
  - **前提知識**：無。

- **[defusedxml 專案說明](https://pypi.org/project/defusedxml/)**
  - **讀哪裡**：README 的 attack vectors 表與各 parser 的嚴格替換 API——它逐條把 Python XML 解析器的「寬容預設」列出來，正是本章對照表 XML 那一列的完整版。
  - **和本章的關聯**：原則 2「歧義即拒」在 XML 這個 domain 的現成落地；對照表教你辨認開關，這裡給你直接能換上的安全替代。
  - **前提知識**：[Ch 21](./21-xml-parsing-abyss.md)。

- **[WHATWG URL Standard — 4.4 URL serializing](https://url.spec.whatwg.org/#url-serializing)**
  - **讀哪裡**：serializing 一節——原則 1「用解析結果重建無歧義 URL」就是 parse 後再 serialize，這段定義了怎麼 serialize 才無歧義。
  - **和本章的關聯**：本章 `safe()` 的 `rebuilt` 就是手工 serialize；正式做法是用標準的 serializer。
  - **前提知識**：[Ch 18](./18-url-parsing-differentials.md)。

### 部落格 / 研究

- **[How to Break XML Signature and XML Encryption](https://www.nds.rub.de/research/publications/)** 一類 XML 簽章防禦研究（Ruhr-Uni Bochum NDS 團隊）
  - **這篇說什麼**：XML 簽章繞過的根因與防禦——結論正是本章原則 1、5：驗簽與取值必須看同一份、同一個 parser 的結果。
  - **讀哪裡**：防禦建議一節；對照本課 [Ch 22–24](./22-xml-canonicalization.md)。
  - **為什麼值得讀**：它示範了「防禦原則收斂」——一個看似 XML 專屬的洞，根治法和 URL/路徑完全同構。
  - **前提知識**：[Ch 21–24](./21-xml-parsing-abyss.md)。

### 書籍

- **《Secure by Design》** — Johnsson、Deogun、Sawano
  - **這本書的定位**：把「用型別與架構讓錯誤寫不出來」講到底，本章進階「型別約束」的完整版。
  - **讀哪幾章**：講 domain primitives 與 validation at the boundary 的章節與本章原則 1、4 最相關。

- **《The Tangled Web》** — Michał Zalewski
  - **這本書的定位**：瀏覽器與 web 解析歧義的經典，解釋了「為什麼寬容解析是安全災難」的歷史與機制。
  - **讀哪幾章**：講 content sniffing、URL/HTML 解析歧義的章節與本課 Part 3、5 及本章原則 2 最相關。

防禦原則收束完了，但找到並修好一個 confusion，只是工作的一半——你還得讓**別人**（通常是廠商）相信它值得修。下一章談揭露與影響評估：為什麼這類洞廠商常回「won't fix」、CVSS 怎麼評這種跨元件洞、怎麼把影響寫清楚到讓廠商願意動手。

→ [Ch 40 揭露與影響評估](./40-disclosure-impact.md)
