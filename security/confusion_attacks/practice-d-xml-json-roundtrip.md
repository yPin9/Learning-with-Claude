# 練習 D — XML／JSON round-trip 差分

> **目標**：把 Ch 21–25 學到的 XML／JSON／YAML 歧義機制拼成一個**偵測工具**。你要寫一個 round-trip 差分器：對 XML／JSON 餵一批測試向量給 ≥2 個 parser／序列化器，自動標出「parse 後再序列化不一致（round-trip 不保真）」「兩個 parser／策略取值不同」「JSON 重複鍵」，並報出可疑的 signature-wrapping 與重複鍵風險點。完成後你驗證的是：能把前五章的「分歧理論」變成一支能放進 CI 的自動偵測，而不只是手動試。

## 背景與動機

Ch 21–25 每一章都讓你**手動**看到一個分歧：lxml vs ET 對實體的處理、兩份 XML 的 C14N 收斂、三個 XPath 取到三個身分、含註解的 NameID 讀出兩個使用者、JSON 重複鍵取首 vs 取尾。手動一個個試，是學習；但真實系統的 XML／JSON 輸入成千上萬，你需要的是一支**自動把可疑樣本挑出來**的工具——這正是 [Ch 3](./03-parser-differential-theory.md) 差分測試哲學的落地，也是你之後放進 CI（[Ch 36](./36-systematic-differential-testing.md)）的那塊肌肉。

這支工具的定位是**偵測器**，不是攻擊工具。它的輸出是「這個樣本可疑，因為 parser A 和 parser B 對它看法不同」——分歧本身是訊號，是否可利用由人判斷（[Ch 3](./03-parser-differential-theory.md) 踩雷 2）。它要能接 Part 4 每一章的樣態：XXE 前兆、round-trip 不保真、文字切斷（CVE-2017-11427 一族）、XSW 前兆（重複安全節點）、JSON 重複鍵。

> **授權前提**：所有測試向量都是你自己構造的最小示意文件，在本機自架環境跑。工具的用途是「對你自己的系統輸入做偵測」或「在 CI 裡回歸測試你自己的 parser 組態」，不是對他人系統送 payload。

## 任務規格

寫一個 `roundtrip_differ.py`，對一批測試向量做以下檢查並產出報告：

- **輸入**：一組 XML 位元組向量、一組 JSON 字串向量（可內建，也可從檔案讀）。
- **XML 每個向量要檢查**：
  - **round-trip 差分**：用 ≥2 個 parser（至少 `lxml` 與 stdlib `xml.etree.ElementTree`）各做 `parse → serialize`，比對輸出是否相同。不同 → 標「可疑」。
  - **文字切斷訊號**：偵測「值欄位的文字被註解（或其他子節點）切斷」——即 `.text`（取首段）與 `itertext()`（串接全部）不同，且該元素含註解子節點。這是 [Ch 24](./24-saml-parser-differential.md) 的 NameID 截斷樣態。
  - **XSW 前兆**：安全關鍵節點（`Assertion`／`NameID`／`Subject`／`Signature`）出現多於一個時，報風險。這是 [Ch 23](./23-xml-signature-wrapping.md) 的指紋。
- **JSON 每個向量要檢查**：
  - **重複鍵偵測**：用「保留所有 pair」的方式解析，報出重複的鍵（含巢狀）。
  - **取首 vs 取尾差分**：分別用「取首」和「取尾（預設）」解析，不同 → 標「可疑」。
- **輸出格式**：每個向量一段，清楚標出哪些檢查命中、命中的細節（取到的不同值、重複的鍵）。
- **禁止**：不要為了「製造」分歧而送 payload 給任何外部系統；工具只在本機對向量運算。
- **函式庫**：XML 用 `lxml` + stdlib `ElementTree`；JSON 用 stdlib `json`（加分題可加 Node 或 YAML）。

## 期望輸出範例

```
輸入：<NameID>admin@trusted.com<!---->.evil.com</NameID>
輸出：round-trip 可疑（lxml 保留註解、ET 刪註解）
      [!] 文字切斷 <NameID> 取首='admin@trusted.com' 串接='admin@trusted.com.evil.com'
```

```
輸入：{"role": "user", "role": "admin"}
輸出：[!] 重複鍵：['role']
      取首/取尾 可疑：取首 {'role':'user'} / 取尾 {'role':'admin'}
```

```
邊界輸入：<r><a>1</a></r>  （乾淨文件）
輸出：round-trip 一致、文字切斷 無、無 XSW 風險 —— 工具不亂報
```

## 如果你卡住了

1. **round-trip 怎麼比**：parse 成樹、再 serialize 回字串，比兩個 parser 的輸出字串。注意 ET 預設**丟棄註解、改寫命名空間前綴**（Ch 24 實測過），這正是你要抓的分歧來源之一。
2. **「文字切斷」怎麼精準偵測而不亂報**：關鍵是只在「元素同時含文字 + 含註解子節點」時才比 `.text` vs `itertext()`。純結構元素（有子元素但本來就不是值欄位）不該報——用「有沒有註解子節點」當閘門。
3. **JSON 重複鍵怎麼抓**：`json.loads` 的 `object_pairs_hook` 會拿到**原始 pair 清單**（含重複），在 hook 裡記錄哪個鍵出現過兩次即可。巢狀物件每一層都會呼叫 hook，所以巢狀重複也抓得到。
4. **取首怎麼實作**：預設 `json.loads` 取尾；取首用 `object_pairs_hook`，遇到已存在的鍵就跳過（`setdefault`）。
5. **判分歧用 `set`**：沿用 [Ch 3](./03-parser-differential-theory.md) `differ.py` 的哲學——把多個 parser 的結果丟進 `set`，`len > 1` 就是分歧。這讓工具天然支援 2 個以上的 parser。

## 實作步驟建議

### Step 1：XML round-trip 差分
寫 `xml_roundtrip_lxml` 與 `xml_roundtrip_et`，各自 `parse→serialize`。對一個含註解的向量跑，確認兩者輸出不同（ET 會把註解刪掉）。

### Step 2：文字切斷訊號
走訪每個元素，對「含註解子節點」的元素比 `.text` 與 `itertext()`。對 `<NameID>admin@trusted.com<!---->.evil.com</NameID>` 應命中。

### Step 3：XSW 前兆
用 XPath `//*[local-name()='Assertion']` 等數安全節點，多於一個就報。對「兩個 Assertion」的向量應命中。

### Step 4：JSON 重複鍵 + 取首/取尾
用 `object_pairs_hook` 抓重複鍵、做取首/取尾差分。對 `{"role":"user","role":"admin"}` 應命中重複鍵與取首/取尾分歧。

### Step 5：整合與測試
把 XML／JSON 檢查串成一支 CLI，內建測試向量表，跑出報告。確認乾淨向量（`<r><a>1</a></r>`、`{"role":"admin"}`）**不**亂報。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作（roundtrip_differ.py，已在 WSL / lxml 6.2.1 / Python 3.10 實測）</summary>

```python
#!/usr/bin/env python3
"""roundtrip_differ.py — XML/JSON round-trip 差分偵測器（練習 D 參考解答）

對每個測試向量，餵給 >=2 個 parser，標出：
  - round-trip 不一致（parse->serialize 後位元組不同）
  - 文字切斷（值欄位文字被註解切斷 → 取首 vs 串接不同）
  - signature-wrapping 風險（文件含多個同名安全關鍵節點）
  - JSON 重複鍵 / 取首 vs 取尾分歧
沿用 Ch3 differ.py 的哲學：分歧本身就是訊號，是否可利用由人判斷。
"""
import json
import lxml.etree as LET
import xml.etree.ElementTree as ET

VERDICT = {True: "[!] 可疑", False: "    一致"}

# ---------- XML ----------
def xml_roundtrip_lxml(data: bytes) -> str:
    return LET.tostring(LET.fromstring(data)).decode()

def xml_roundtrip_et(data: bytes) -> str:
    return ET.tostring(ET.fromstring(data), encoding="unicode")

def xml_text_split_signal(data: bytes):
    """偵測『值欄位的文字被註解切斷』這個 smuggling 樣態。
    對每個葉節點：若它同時含文字又含註解子節點，.text(取首段) 與
    itertext(串接全部) 會不同 —— 這正是 CVE-2017-11427 一族的訊號。"""
    root = LET.fromstring(data)
    hits = []
    for el in root.iter():
        has_comment = any(e.tag is LET.Comment for e in el)
        if has_comment:
            first = (el.text or "")
            merged = "".join(el.itertext())
            if first != merged:
                hits.append((LET.QName(el).localname, first, merged))
    return hits

def xml_assertion_risk(data: bytes):
    """回報安全關鍵節點是否重複（signature-wrapping 前兆）。"""
    root = LET.fromstring(data)
    names = ("Assertion", "NameID", "Subject", "Signature")
    counts = {n: len(root.xpath(f"//*[local-name()='{n}']")) for n in names}
    return {n: c for n, c in counts.items() if c > 1}

def check_xml(name, data: bytes):
    print(f"--- XML: {name} ---")
    results = {}
    for pname, fn in (("lxml", xml_roundtrip_lxml), ("ET", xml_roundtrip_et)):
        try:
            results[pname] = fn(data)
        except Exception as e:
            results[pname] = f"<ERR {type(e).__name__}>"
    diff = len(set(results.values())) > 1          # Ch3 的 set 哲學：>1 = 分歧
    print(f"  round-trip  {VERDICT[diff]}")
    for k, v in results.items():
        print(f"      {k:5}: {v}")
    try:
        hits = xml_text_split_signal(data)
        if hits:
            for tag, first, merged in hits:
                print(f"  [!] 文字切斷 <{tag}> 取首={first!r} 串接={merged!r}")
        else:
            print(f"  文字切斷        無")
    except Exception as e:
        print(f"  文字切斷    <ERR {type(e).__name__}>")
    try:
        dup = xml_assertion_risk(data)
        if dup:
            print(f"  [!] XSW 風險：重複的安全關鍵節點 {dup}")
    except Exception:
        pass
    print()

# ---------- JSON ----------
def json_dupkeys(data: str):
    seen, dups = set(), set()
    def hook(pairs):
        for k, _ in pairs:
            if k in seen:
                dups.add(k)
            seen.add(k)
        return dict(pairs)      # 取尾（Python / Node 預設）
    json.loads(data, object_pairs_hook=hook)
    return dups

def json_first_vs_last(data: str):
    def first(pairs):
        d = {}
        for k, v in pairs:
            d.setdefault(k, v)  # 取首
        return d
    return json.loads(data, object_pairs_hook=first), json.loads(data)

def check_json(name, data: str):
    print(f"--- JSON: {name} ---")
    try:
        dups = json_dupkeys(data)
        firstd, lastd = json_first_vs_last(data)
    except Exception as e:
        print(f"  <ERR {type(e).__name__}: {e}>\n")
        return
    if dups:
        print(f"  [!] 重複鍵：{sorted(dups)}")
    diff = firstd != lastd
    print(f"  取首/取尾   {VERDICT[diff]}")
    if diff:
        print(f"      取首: {firstd}")
        print(f"      取尾: {lastd}")
    print()

if __name__ == "__main__":
    xml_vectors = {
        "normal":          b"<r><a>1</a></r>",
        "comment-in-text": b"<NameID>admin@trusted.com<!---->.evil.com</NameID>",
        "mixed+comment":   b'<a:r xmlns:a="urn:x"><b>1</b><!--c--><b>2</b></a:r>',
        "two-assertions":  b'<Response><Assertion><NameID>admin</NameID></Assertion>'
                           b'<Assertion><NameID>alice</NameID><Signature/></Assertion></Response>',
    }
    json_vectors = {
        "normal":     '{"role": "admin"}',
        "dup-key":    '{"role": "user", "role": "admin"}',
        "dup-nested": '{"u": {"id": 1, "id": 2}}',
    }
    for n, d in xml_vectors.items():
        check_xml(n, d)
    for n, d in json_vectors.items():
        check_json(n, d)
```

**解答說明**：

- **`set` 哲學**：`round-trip` 判分歧用 `len(set(results.values())) > 1`，沿用 [Ch 3](./03-parser-differential-theory.md) `differ.py`，天然支援 2 個以上 parser——想加第三個 parser（例如 `xmltodict` 或 Node）只要再塞一個函式進 tuple。
- **文字切斷的閘門**：`has_comment` 這個條件是避免亂報的關鍵。沒有它，任何「有子元素的元素」`.text` 都會不等於 `itertext()`（因為子元素的文字不在 `.text` 裡），於是乾淨文件也被誤報。加上「必須含註解子節點」，就把訊號收斂到真正的 smuggling 樣態。這是把 Ch 24 的手動觀察變成**精準**偵測的那一步。
- **XSW 前兆用 `local-name()`**：真實 SAML 有命名空間（`saml:Assertion`），用 `local-name()` 忽略前綴才抓得到，也順帶避開命名空間宣告差異。
- **JSON `object_pairs_hook`**：一支 hook 同時服務「偵測重複」與「取首/取尾」。注意巢狀物件每層都會呼叫 hook，所以 `dup-nested` 的內層 `id` 重複也抓得到。
- **誠實的限界**：這支工具報的是**候選**，不是漏洞。`mixed+comment` 會因為 `<r>` 含註解且 `.text`（空）≠ `itertext()`（`'12'`）而命中「文字切斷」——但 `<r>` 是結構容器、不是值欄位，這是「可接受的保守誤報」。延伸挑戰會請你把它收斂成「只報葉節點」。

</details>

## 測試用例

以下是參考解答在 WSL（Python 3.10.12 / lxml 6.2.1）跑出的**真實輸出**節錄，可當你的驗收基準：

| 向量 | 類型 | 預期命中 | 實測輸出重點 |
|---|---|---|---|
| `<r><a>1</a></r>` | XML 乾淨 | 無（不亂報） | round-trip 一致、文字切斷 無、無 XSW |
| `<NameID>admin@trusted.com<!---->.evil.com</NameID>` | XML 文字切斷 | round-trip + 文字切斷 | 取首`'admin@trusted.com'` 串接`'admin@trusted.com.evil.com'` |
| `<a:r xmlns:a="urn:x"><b>1</b><!--c--><b>2</b></a:r>` | XML round-trip | round-trip（+保守誤報文字切斷） | lxml 保留註解+前綴 `a`、ET 刪註解+前綴 `ns0` |
| 兩個 Assertion（admin 無簽、alice 有簽） | XML XSW | round-trip + XSW 風險 | `{'Assertion': 2, 'NameID': 2}`；ET 把 `<Signature/>` 寫成 `<Signature />` |
| `{"role": "admin"}` | JSON 乾淨 | 無 | 取首/取尾 一致 |
| `{"role": "user", "role": "admin"}` | JSON 重複鍵 | 重複鍵 + 取首/取尾 | 取首`{'role':'user'}` 取尾`{'role':'admin'}` |
| `{"u": {"id": 1, "id": 2}}` | JSON 巢狀重複 | 重複鍵 + 取首/取尾 | 重複鍵`['id']`，巢狀也抓到 |

完整實測輸出（供對照）：

```text
--- XML: comment-in-text ---
  round-trip  [!] 可疑
      lxml : <NameID>admin@trusted.com<!---->.evil.com</NameID>
      ET   : <NameID>admin@trusted.com.evil.com</NameID>
  [!] 文字切斷 <NameID> 取首='admin@trusted.com' 串接='admin@trusted.com.evil.com'

--- XML: two-assertions ---
  round-trip  [!] 可疑
      lxml : ...<Assertion><NameID>alice</NameID><Signature/></Assertion>...
      ET   : ...<Assertion><NameID>alice</NameID><Signature /></Assertion>...
  [!] XSW 風險：重複的安全關鍵節點 {'Assertion': 2, 'NameID': 2}

--- JSON: dup-key ---
  [!] 重複鍵：['role']
  取首/取尾   [!] 可疑
      取首: {'role': 'user'}
      取尾: {'role': 'admin'}
```

## 延伸挑戰（加分）

- **挑戰一：加入 XXE／實體偵測。** 把 [Ch 21](./21-xml-parsing-abyss.md) 的樣態（`<!DOCTYPE`、`<!ENTITY`、`SYSTEM`、`PUBLIC`、參數實體）做成靜態掃描，對含外部實體的向量標「高危」。再加一個「用 defusedxml 當鏡子」的差分：defusedxml 拒收而 lxml 收下 → 報警。
- **挑戰二：加 YAML。** 用 PyYAML 把 [Ch 25](./25-json-yaml-differentials.md) 的 Norway 問題做成偵測：對每個值試 `safe_load`，若「加引號」與「不加引號」解出不同型別（`no` → `False` vs `'no'`），標「型別混淆風險」。
- **挑戰三：加第三個 parser，看分裂線。** JSON 加 Node（`subprocess` 呼叫 `node -e`）、XML 加 `xmltodict`，把二元分歧升級成「誰和誰同隊」的多方差分（[Ch 3](./03-parser-differential-theory.md)）。輸出每個向量的分群，而不只是布林。
- **挑戰四：把誤報收斂成只報葉節點。** 修 `xml_text_split_signal`，只對「沒有元素子節點、只有文字+註解」的真葉節點報文字切斷，消掉 `mixed+comment` 那個 `<r>` 的保守誤報。想清楚這樣會不會漏掉某些真實樣態。
- **挑戰五：做成 CI 門檻。** 把工具包成「對一批既有樣本跑，任何新增的分歧就 exit 非零」，放進 [Ch 36](./36-systematic-differential-testing.md) 說的 CI 回歸——這就是把偵測變成持續防線的最後一哩。

## 自我檢核

- [ ] 工具能對同一份 XML 用 ≥2 個 parser 做 round-trip 並正確標出分歧（含 ET 刪註解、改前綴）。
- [ ] 能精準偵測「文字被註解切斷」而**不**對乾淨文件亂報（理解 `has_comment` 閘門的作用）。
- [ ] 能偵測 JSON 重複鍵（含巢狀）並做取首/取尾差分。
- [ ] 能報出 XSW 前兆（重複安全節點），並說明它為什麼只是「候選」不是「漏洞」。
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自取捨（例如誤報收斂的策略）。
- [ ] 能把這支工具接到 CI 的思路講清楚（分歧回歸測試）。

Part 4 到此收束：你從 XML 的實體深淵、C14N 的位元組等價、XSW 的節點錯位、SAML 的文字錯位，一路走到 JSON／YAML 的重複鍵與型別混淆，最後把它們全焊進一支偵測器。下一個 Part 把戰場換到最容錯的文法——HTML，看淨化器與瀏覽器怎麼對同一段標記建出不同的樹（mutation XSS）。

→ [Ch 26 HTML 容錯解析：foster parenting 與 foreign content](./26-html-tolerant-parsing.md)
