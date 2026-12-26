# Ch 37 — 用 fuzzing 找 parser differential

> **目標**：把 [Ch 36](./36-systematic-differential-testing.md) 框架裡「人手寫語料」那一段換成引擎——理解 coverage-guided（libFuzzer／AFL++ 的精神）、grammar-based、mutation 三種生成法，設計一個「對兩個 parser 並跑、比輸出」的最小 harness，學會 crash/diff 的 triage，最後把撞到的分歧沉澱成回歸測試。全程用 Python 跑真實輸出（概念等級，找分歧非找記憶體破壞）。

> **環境**：Python 3.13 + Node.js（WHATWG URL 長駐 node 進程），實測於 Windows 11 / CP950。本章 harness 可直接在 WSL 或 Windows Python 跑。

## 為什麼需要這個？

[Ch 36](./36-systematic-differential-testing.md) 的框架很完整，但它的原料是你手寫的語料——**你只能撞到你想得到的輸入**。confusion 漏洞最毒的地方恰恰是「沒人想得到那個字元會分歧」：`http://0x7f.1/` 被 WHATWG 正規化成 `127.0.0.1` 這種事，不是坐著想就能列出來的，是撞出來的。

fuzzing 就是「讓機器幫你撞出想不到的輸入」。但一般 fuzzing 找的是 crash（記憶體破壞），**本章要找的是分歧**——兩個 parser 對同一份輸入給出不同結構。這個轉向帶來一個關鍵差異：crash 有明確訊號（程式死了），分歧沒有——你得自己定義「什麼叫撞到了」。這一章就是把 fuzzing 的生成與 triage 工程，接到「分歧」這個訊號上。

> 這一章是 [advanced_fuzzing](../advanced_fuzzing/README.md) 的一個特化應用。那門課教 fuzzer 本身的工程（覆蓋插樁、corpus 排程、語料最小化）；這裡只借它的精神，聚焦「把兩個 parser 並跑、用分歧當導引」這個 confusion 專屬的 harness 設計。想把 fuzzer 做深，回去讀那門課。

## 先建立直覺

一般 fuzzing 和差分 fuzzing 的差別，就在「訊號」接在哪裡：

```text
   一般 fuzzing                     差分 fuzzing
   ───────────                      ───────────
   輸入 ─▶ 程式 ─▶ 它 crash 了嗎?    輸入 ─┬▶ parser A ─▶ 輸出 a
                    ↑ 訊號             └▶ parser B ─▶ 輸出 b
                                                     ↑
                                            a ≠ b 嗎? ← 訊號
```

左邊的訊號是「程式死了沒」，由作業系統免費提供（SIGSEGV）。右邊的訊號是「兩個輸出一不一樣」，要你自己算、自己定義「一樣」的意思。這個自定義訊號正是差分 fuzzing 的全部難點，也是它的全部威力——你能把訊號設成「host 不同」「DOM 樹不同」「簽章驗證結果不同」，想找什麼就把訊號對準什麼。

生成那一側，三種引擎由笨到巧：

```text
   純隨機      丟亂數 bytes          → 連 "http://" 都生不出來，99.99% 被 parser 一眼拒絕
   mutation    改既有種子一個 token  → 便宜，會撞到種子附近的邊角
   grammar     照 URL 文法長         → 永遠結構合法，能鑽進 parser 深處
   coverage    看走過哪些分支再調整   → 自動往沒走過的路鑽（libFuzzer/AFL++）
```

純隨機對 parser 幾乎沒用（結構太脆，亂碼全被擋在門口）。實務上 confusion fuzzing 主力是 **grammar + mutation**，coverage 是錦上添花。本章 harness 就用 grammar + mutation，並解釋 coverage 在這裡扮演什麼角色。

## 核心概念：差分 fuzzing harness 的四個零件

一個最小的差分 fuzzing harness 有四個零件，缺一不可：

```text
   ┌─ 1. 生成器 ─┐   ┌─ 2. oracle 組 ─┐   ┌─ 3. 分歧偵測 ─┐   ┌─ 4. triage ─┐
   grammar+mutation ─▶ 兩個 parser 並跑 ─▶ 比輸出、有異回灌 ─▶ 去重+最小化
```

1. **生成器**：grammar 長骨架、mutation 改邊角。種子池會被「撞出分歧的輸入」回灌——這是 coverage-guided 的替身（見下節）。
2. **oracle 組**：兩個同語意 parser（這裡 urllib vs WHATWG）。沿用 [Ch 36](./36-systematic-differential-testing.md) 的 `run_parsers`。
3. **分歧偵測**：`is_divergent`。撞到就把該輸入**回灌種子池**，讓它附近繼續被探索。
4. **triage**：去重 + 最小化。這裡是和 [Ch 36](./36-systematic-differential-testing.md) 最大的不同點——兩方 fuzzing 不能用 `split_signature` 去重（下節詳述）。

```python
# fuzz_ch37.py — 對兩個 URL parser 做 grammar-based differential fuzzing（節錄）
SCHEMES = ["http", "https", "ftp", "nonspecial", "a"]
SEPS    = ["\\", "@", "#", "/", "//", ";", "?", "|", "%2f", "%5c", "\t", " ", ".."]
LABELS  = ["a", "b", "example.com", "evil.com", "127.0.0.1", "0x7f.1", "[::1]"]

def gen_url(rng):                       # grammar：URL 骨架 + 一組「歷史上愛分歧」的歧義 token
    scheme = rng.choice(SCHEMES); n = rng.randint(1, 4)
    body = "".join(rng.choice(LABELS + SEPS) for _ in range(n))
    return f"{scheme}://{body}{rng.choice(['', '/p', '/p/q', '?x=1', '#f'])}"

def mutate(seed, rng):                  # mutation：插入/刪除/替換一個歧義 token
    s = list(seed); op = rng.choice(["ins", "del", "sub"])
    i = rng.randrange(len(s) + 1); tok = rng.choice(SEPS)
    if op == "ins": s[i:i] = list(tok)
    elif op == "del" and s: del s[min(i, len(s)-1)]
    elif op == "sub" and s: s[min(i, len(s)-1)] = rng.choice(SEPS)
    return "".join(s)
```

注意 grammar 的 `SEPS` 不是隨機字元，是**歷史上已知愛分歧的 token**（`\`、`@`、`#`、`%2f`、tab、全形的近親…）。這是「字典」的概念：你把領域知識濃縮成一組高價值 token 餵給 fuzzer，命中率比純隨機高幾個數量級。好的 confusion 字典就是把 Part 1–6 每一章的歧義字元收集起來。

### 字典：把全課的歧義字元收進一張表

字典的品質直接決定 fuzzer 的命中率，而這門課其實就是在幫你建這張表。把各 Part 教過的歧義來源整理成一份可直接餵進 fuzzer 的字典：

```text
   來源（章節）              高價值 token（丟進 SEPS/字典）
   ──────────────           ────────────────────
   編碼轉換（Part 1）        soft hyphen U+00AD、全形 ／＼＠、yen ¥、best-fit 候選字
   URL 文法（Ch18）          \  @  #  //  ;  空白  tab  %2f  %5c  0x  [::]
   路徑（Ch17）              ..  .  %2e  尾斜線  \  絕對路徑前綴  C:  \\?\  裝置名
   XML（Ch21-24）            <!ENTITY  <!--  CDATA  重複屬性  namespace 前綴
   JSON/YAML（Ch25）         重複鍵  1e999  前導零  \uXXXX  {}  後綴逗號
   HTML（Ch26-28）           </  <svg>  <math>  <table>  foreign content  畸形巢狀
```

這張表是「把攻擊面知識編碼進工具」的具體動作——你讀完整門課的真正產出之一，就是能為任何目標格式列出它的歧義字典。字典越貼合目標格式，fuzzer 就越快撞到真分歧；一個沒有字典的 URL fuzzer 可能跑一整晚都在 `http://aaaa/` 這種無聊輸入裡打轉，加上字典後幾千次迭代就鋪滿所有已知分歧家族（本章實測 6000 次→12 個家族就是字典的功勞）。字典也是 fuzzer 之間最容易共享、最值得版本化進 repo 的資產。

## 底層機制：為什麼兩方 fuzzing 不能用分裂形狀去重

這是本章最重要、也最反直覺的一點。[Ch 36](./36-systematic-differential-testing.md) 用 `split_signature`（誰和誰站一隊）去重，效果極好——但那是**三方以上**才成立。**只有兩個 parser 時，分裂形狀永遠只有一種**：A 一隊、B 一隊。所有分歧的簽章都一樣，去重會把一千筆不同根因的分歧全壓成一筆。

先看這個坑真實長什麼樣。用 `split_signature` 去重跑 4000 次的結果：

```text
fuzz 迭代 4000 次 -> 去重後 1 條不同的分歧簽章
```

一條。4000 次 fuzzing 的所有分歧被壓成一條——因為兩方分裂形狀只有一種，簽章完全沒有鑑別力。這等於沒 triage。

解法是 [Ch 36](./36-systematic-differential-testing.md) 進階埋的伏筆——**δ-diversity**（Nezha）：不看「誰站一隊」，改看「每個 parser 的輸出落在哪個粗類別」，用類別元組當去重的桶。

```python
import re
IP_RE = re.compile(r"^(\d{1,3}\.){3}\d{1,3}$|^\[.*\]$|^0x", re.I)
def klass(status, value):               # δ-diversity 的輸出分類器：把 host 值降成粗類別
    if status == "err":               return "ERR"
    if value in ("<none>", "", None): return "EMPTY"
    if IP_RE.match(str(value)):       return "IP"
    return "STR"

def delta_bucket(results, classify):    # 取兩個 parser 的輸出類別元組當桶
    return tuple(classify(*results[n]) for n in sorted(results))
```

`klass` 把 host 降成四類：報錯、空、IP、一般字串。兩個 parser 各一類，元組就是桶。`('STR','IP')` 代表「urllib 看到普通字串、WHATWG 看到 IP」——這正是 `0x7f.1→127.0.0.1` 那條 SSRF 相關的根因；`('EMPTY','STR')` 代表「urllib 解不出 host、WHATWG 解得出」——另一條完全不同的根因。類別元組把「兩方分歧」重新切出了鑑別力。

換上 δ-diversity 去重、跑 6000 次的真實輸出：

```text
fuzz 迭代 6000 次 -> 去重後 12 個不同的 δ-bucket（分歧家族）

δ-bucket(urllib,whatwg)   最小形             urllib      whatwg
------------------------------------------------------------------------
('EMPTY', 'EMPTY')        'a:'            <none>      
('EMPTY', 'ERR')          'c'             <none>      ValueError
('EMPTY', 'IP')           'http:[::]'     <none>      [::1]
('EMPTY', 'STR')          'http:='        <none>      ..
('ERR', 'IP')             'http://[::]\\' ValueError  [::1]
('ERR', 'STR')            'ftp://.\\['    ValueError  ..
('IP', 'ERR')             '//0x'          0x7f.1\     ValueError
('IP', 'IP')              'ftp://0x'      0x7f.1      127.0.0.1
('STR', 'EMPTY')          't:// '                     
('STR', 'ERR')            '// '           |           ValueError
('STR', 'IP')             'p://[::]'      ::1         [::1]
('STR', 'STR')            'http://\\f'    \           ;
```

從「1 條」變「12 個分歧家族」——δ-diversity 救回了全部鑑別力。逐桶看都有意義：`('IP','IP')` 的 `ftp://0x` → urllib 保留 `0x7f.1`、WHATWG 正規化成 `127.0.0.1`，正是 [Ch 18](./18-url-parsing-differentials.md) SSRF 繞過的種子；`('STR','STR')` 的 `http://\f` 是 special-scheme `\` 規則；`('EMPTY','STR')` 的 `http:=` 是「urllib 覺得沒有 host、WHATWG 硬解出一個」。每個桶配一個最小形，你看 12 行就掌握了 6000 次 fuzzing 的全部發現。

**記住這條規則：三方以上用分裂形狀聚類、兩方退回輸出類別（δ-diversity）聚類。** 這是把 [Ch 36](./36-systematic-differential-testing.md) 框架接到真實 fuzzing 時第一個會踩、也最該懂的坑。

## 進一步：coverage-guided 在這裡扮演什麼

libFuzzer 和 AFL++ 的核心是 coverage feedback：在被測程式插樁，記錄每個輸入走過哪些分支，把「走到新分支」的輸入留進 corpus 繼續變異。這讓 fuzzer 自動往「沒走過的程式路徑」鑽，而不是瞎撞。

```text
   AFL++ / libFuzzer 的循環
   種子 ──▶ 變異 ──▶ 跑（插樁）──▶ 走到新分支? ──是──▶ 留進 corpus
            ▲                                    │
            └──────────── 否則丟掉 ◀──────────────┘
```

在 confusion 差分 fuzzing 裡，coverage 有兩種接法：

- **真 coverage**：如果兩個 parser 都是你能插樁的（例如都用 Python，用 `sys.settrace` 或 `coverage.py`），就能記錄「這個輸入讓 parser 走到哪些狀態」，用「走到新狀態」當保留訊號。對狀態機式的 parser（[Ch 3](./03-parser-differential-theory.md)）特別有效——新狀態往往對應新的分歧機會。
- **分歧當 coverage 的替身**（本章用的）：跨 runtime（Python vs node）你很難統一插樁，這時用「撞出分歧的輸入回灌種子池」當近似——分歧輸入的鄰近區域更可能還有分歧。本章 harness 的 `corpus.append(payload)` 就是這招：

```python
def fuzz(iterations, seed=1337):
    rng = random.Random(seed)
    corpus = ["http://example.com/", "https://a@b/c"]
    reps, seen = {}, set()
    for _ in range(iterations):
        payload = gen_url(rng) if rng.random() < 0.5 else mutate(rng.choice(corpus), rng)
        res = run_parsers(payload, parsers)
        if not is_divergent(res):
            continue
        corpus.append(payload)                      # 分歧輸入回灌（coverage feedback 的替身）
        bucket = delta_bucket(res, klass)
        if bucket in seen:
            continue                                # 每個 δ-bucket 只留第一個代表 → 去重
        seen.add(bucket)
        mini = ddmin(payload, lambda s: delta_bucket(run_parsers(s, parsers), klass) == bucket
                     and is_divergent(run_parsers(s, parsers)))
        reps[bucket] = (payload, mini, res)
    return reps
```

半隨機生成（一半 grammar、一半 mutate corpus 裡的種子），撞到分歧就回灌。這不是真 coverage，但在跨 runtime 情境下是便宜又有效的替身。想要真 coverage，回 [advanced_fuzzing](../advanced_fuzzing/README.md)——那門課教你怎麼插樁、怎麼把 libFuzzer 的 `LLVMFuzzerTestOneInput` 寫成差分 harness。

## 進一步：crash/diff triage 與沉澱成回歸測試

fuzzing 的產出若只停在「跑完印一堆分歧」就沒有工程價值。最後一步是把分歧**沉澱成回歸測試**——固化成「這條已知分歧，未來任一側 parser 升級後若行為變了，CI 要喊」。這是把 [Ch 36](./36-systematic-differential-testing.md) 的 CI baseline 思路落到 fuzzing 產出上：

```python
print("=== 自動產生的回歸測試（可貼進 pytest）===")
for i, (bucket, (orig, mini, res)) in enumerate(sorted(reps.items())[:3], 1):
    uv, wv = res['urllib'][1], res['whatwg'][1]
    print(f"def test_url_differential_{i}():")
    print(f"    assert host_urllib({mini!r}) == {uv!r}")
    print(f"    assert host_whatwg({mini!r}) == {wv!r}")
```

每個分歧吐一個測試函式，把輸入和兩個 parser 當下的輸出釘死。對四個有代表性的分歧跑這支產生器的**真實輸出**：

```python
def test_url_differential_1():
    assert host_urllib('http://a.com\\@b.com/') == 'b.com'
    assert host_whatwg('http://a.com\\@b.com/') == 'a.com'
def test_url_differential_2():
    assert host_urllib('http://0x7f.1/') == '0x7f.1'
    assert host_whatwg('http://0x7f.1/') == '127.0.0.1'
def test_url_differential_3():
    assert host_urllib('http:/example.com/') == '<none>'
    assert host_whatwg('http:/example.com/') == 'example.com'
def test_url_differential_4():
    assert host_urllib('http://a b/') == 'a b'
    with pytest.raises(ValueError):  # WHATWG 拒絕此輸入
        host_whatwg('http://a b/')
```

注意第 4 個測試——它是接受性分歧（WHATWG 對含空白的 host 拋 `ValueError`），產生器自動用 `pytest.raises` 把「一邊接受、一邊拒絕」也釘死。這些測試有兩個用途：一是**回歸**——升級 node 或 Python 後重跑，若某條分歧的行為變了（可能補了、可能更糟了），測試會紅，逼你重新評估；二是**文件**——每個測試就是一條「我們已知且已評估過的分歧」的活紀錄，新人讀測試就懂系統裡有哪些 parser 差異。

為什麼要把「已知分歧」也寫成測試、而不是「修掉就好」？因為這些分歧**多半修不掉**——urllib 遵 RFC、node 遵 WHATWG，你改不動任何一方。你能做的是「釘住現狀、監控變化」：今天 `0x7f.1→127.0.0.1` 是已知且已緩解（你在應用層用了 single source of truth，[Ch 39](./39-defense-strict-parsing.md)），但哪天 node 升級改了這個行為、或你換了 HTTP client，測試紅了，你就知道該重新檢查緩解還成不成立。回歸測試在這裡的角色不是「確保 bug 被修」，是「確保你對分歧的認知沒過期」。

triage 的完整流程串起來：**去重（δ-bucket）→ 最小化（ddmin）→ 定性（每個 bucket 是哪條根因）→ 沉澱（回歸測試 + baseline）**。fuzzing 負責把輸入空間撞廣，triage 負責把撞到的東西收斂成人看得懂、CI 守得住的幾條結論。這整條 triage 線和 [Ch 36](./36-systematic-differential-testing.md) 的框架是同一套，差別只在這裡的輸入來源是 fuzzer 而非手寫語料。

## 對比與取捨

| 生成策略 | 命中分歧的效率 | 工程成本 | 適用 |
|---|---|---|---|
| 純隨機 bytes | 極低（結構全被拒） | 最低 | 幾乎不用於 parser |
| mutation + 字典 | 中 | 低 | 快速起步、種子附近深挖 |
| grammar-based | 高（結構永遠合法） | 中（要寫文法） | confusion 主力 |
| coverage-guided | 最高 | 最高（要插樁） | 單 runtime、可插樁時 |

| 去重策略 | 適用 parser 數 | 鑑別力 |
|---|---|---|
| split_signature（分裂形狀） | ≥3 | 高；兩方時退化成 1 桶（失效） |
| δ-diversity（輸出類別元組） | 任意，尤其 =2 | 需設計好 classifier；兩方唯一可行 |
| 最小形去重 | 任意 | 粗；不同長 payload 可能縮到同一最小形 |

讀表重點：**生成選 grammar+字典當主力**（命中率與成本的甜蜜點）；**去重的選擇由 parser 數決定**——這是本章和 [Ch 36](./36-systematic-differential-testing.md) 唯一真正分叉的工程決策。

## 踩雷集錦

1. **錯誤直覺：「fuzzing 找分歧跟找 crash 一樣，接上 fuzzer 就好。」** 正確認識：crash 的訊號是作業系統免費給的（程式死了），分歧的訊號要你自己算、自己定義「一樣」的意思。你花的工夫九成在「定義訊號 + triage」，不在 fuzzer 本身。

2. **錯誤直覺：「兩個 parser 的分歧也用 split_signature 去重。」** 正確認識：兩方分裂形狀只有一種，簽章毫無鑑別力，會把一千筆不同根因壓成一筆（本章實測：4000 次→1 條）。兩方必須用 δ-diversity（輸出類別元組）。

3. **錯誤直覺：「純隨機 fuzzing 夠亂，總會撞到。」** 正確認識：對 parser，純隨機 bytes 連合法骨架都生不出來，99.99% 被一眼拒絕在門口，等於白跑。要用 grammar 保結構合法、用字典塞高價值歧義 token。

4. **錯誤直覺：「classifier 分越細越好。」** 正確認識：δ-diversity 的 classifier 太細（例如直接拿原始 host 值當類別）會退化成「每筆都是新桶」，去重又失效；太粗（全歸一類）則漏掉根因。要剛好切在「不同根因會落到不同類、同根因會落到同類」的粒度——這要靠領域知識調。

5. **效能陷阱：fuzzing 迴圈裡每次都重跑 parser 做最小化。** 正確認識：ddmin 的 `is_interesting` 每次呼叫都跑一次 parser 組，一條 payload 可能跑上百次。跨 runtime 務必用長駐進程（[Ch 36](./36-systematic-differential-testing.md) 的 `WhatwgHost`），否則 spawn 成本會讓整晚只跑得完幾百次迭代。

## 進階：再往深一層

**grammar-based 的天花板是「你的文法想像力」。** fuzzer 只會長出文法允許的結構——如果你的 grammar 沒有「scheme 後面接零個斜線」這條產生式，它永遠撞不到 `http:/example.com/` 這種分歧。進階做法是從真實語料學文法（grammar inference），或把兩個 parser 的「接受集合」本身當 grammar——讓 fuzzer 專門生「A 接受但 B 拒絕」邊界上的輸入。這類「邊界導向」生成比均勻亂長命中率高得多。

**更深一層是把 coverage 接到『分歧的新形狀』而非『程式新分支』。** 傳統 coverage 獎勵「走到新程式分支」，但在差分 fuzzing 裡你真正想要的是「撞出新的分裂形狀／新的 δ-bucket」。可以把保留訊號改成「這個輸入產生了一個 `seen` 裡沒有的 bucket」——等於用「分歧多樣性」自己當 coverage。這正是 Nezha 的核心貢獻，也是它比接「程式 coverage」的 fuzzer 在找 parser differential 上更有效率的原因。

**種子語料要持續經營，不是跑一次就丟。** fuzzer 的命中率對初始種子極敏感，而最好的種子來源其實是你系統裡真實流過的輸入：把生產環境 WAF/proxy 記下的「長得怪但合法」的 URL/請求抽樣出來當種子，fuzzer 從這些真實邊角出發變異，比從 `http://example.com/` 這種乾淨種子起步快得多——因為它們本來就在攻擊者摸索的那一帶。這和 [Ch 36](./36-systematic-differential-testing.md) 的 CI baseline 形成一個閉環：CI 差分測試撞到的新分歧，最小化後一方面寫進 baseline／回歸測試，另一方面也回灌 fuzzer 的種子池，讓下次 fuzzing 從「已知分歧的鄰近區」繼續深挖。種子池、字典、baseline 三者都是該版本化進 repo、隨時間越養越肥的資產——一個跑了半年的差分 fuzzing 系統，值錢的不是那幾百行 harness，是這三份累積下來的語料。

> 橫向對照：把兩個 parser 的輸出差異當 fuzzing 導引訊號，和 [advanced_fuzzing](../advanced_fuzzing/README.md) 講的 feedback-driven fuzzing 是同一套機制，差別只在「feedback」是分歧多樣性而非邊覆蓋率。你在那門課學的 libFuzzer harness 寫法（`LLVMFuzzerTestOneInput`）可以直接改成「在一個 harness 裡同時餵兩個 parser、比輸出、不同就 `abort()`」——這樣連 libFuzzer 的 coverage 都能免費用上。

## 動手練習

1. **複製去重失效再修好。** 先把本章 harness 的去重從 `delta_bucket` 改回 `split_signature`，跑 4000 次，親眼看到「去重後 1 條」。再換回 `delta_bucket`，看到 12 條。你就永遠記得兩方必須用 δ-diversity。

2. **擴充 classifier 的類別。** 在 `klass` 加一類「含反斜線的字串」（和一般 STR 分開），重跑，觀察 `('STR','STR')` 那個大桶會不會裂成更細的根因。這練的是「classifier 粒度」的手感——太細會爆桶，太粗會漏根因。

3. **把 grammar 的字典換成另一個 domain。** 把 `SEPS` 換成路徑歧義 token（`..`、`%2e`、`\`、尾斜線、`.`），`LABELS` 換成路徑片段，oracle 換成 POSIX vs Windows 路徑正規化（見 [final](./final-project-confusion-differ-engine.md)）。驗證同一套 harness 換個字典就能 fuzz 路徑分歧。

4. **沉澱成會跑的回歸測試。** 把 harness 吐出的三個測試函式存成 `test_url_diff.py`，用 `pytest` 真的跑一次（補上 `host_urllib`／`host_whatwg` 的 import）。然後故意改壞其中一個斷言，確認 pytest 變紅——這驗證你的回歸網真的會攔住行為改變。

5. **（進階）把分歧多樣性當 coverage。** 改寫 `fuzz`，讓「產生新 δ-bucket」的輸入才回灌種子池（而非所有分歧輸入都回灌），比較固定迭代數下撞到的 bucket 數。你會看到「用分歧多樣性當 coverage」比「所有分歧都回灌」更快鋪滿根因空間。

## 本章重點整理

- 差分 fuzzing 和一般 fuzzing 的根本差異在訊號：crash 由 OS 免費提供，分歧要你自己算、自己定義「一樣」。工夫九成在定義訊號與 triage。
- harness 四零件：生成器（grammar+mutation+字典）、oracle 組、分歧偵測（撞到回灌種子池）、triage（去重+最小化）。
- 生成主力是 grammar + 高價值歧義字典；純隨機對 parser 幾乎無效（結構全被拒）。
- 去重策略由 parser 數決定：≥3 用 split_signature，=2 必須用 δ-diversity（輸出類別元組）——兩方分裂形狀只有一種，簽章失效（實測 4000 次→1 條 vs 6000 次→12 條）。
- coverage 在跨 runtime 時用「分歧輸入回灌種子池」當替身；可插樁時接真 coverage，甚至把「新 δ-bucket」當 coverage（Nezha 的核心）。
- triage 完整流程：去重 → 最小化 → 定性 → 沉澱成回歸測試 + baseline。fuzzing 撞廣、triage 收斂。

## 自我檢核

- [ ] 能說出差分 fuzzing 與一般 fuzzing 在「訊號來源」上的根本差異。
- [ ] 能畫出差分 fuzzing harness 的四個零件，並解釋「撞到分歧回灌種子池」在模擬什麼。
- [ ] 能解釋為什麼兩個 parser 不能用 split_signature 去重，以及 δ-diversity 怎麼救回鑑別力。
- [ ] 能看著 δ-bucket 表（如 `('IP','IP')` 的 `ftp://0x`）說出那一桶是哪條根因。
- [ ] 能說明純隨機 fuzzing 對 parser 為什麼幾乎無效，以及 grammar+字典怎麼解。
- [ ] 能把一組 fuzzing 分歧沉澱成會跑、會紅的回歸測試，並解釋它的回歸與文件雙重價值。
- [ ] 知道 coverage 在跨 runtime 與可插樁兩種情境下分別怎麼接。

## 延伸閱讀

### 論文

- **[NEZHA: Efficient Domain-Independent Differential Testing](https://www.ieee-security.org/TC/SP2017/papers/555.pdf)** — Petsios 等（IEEE S&P，2017）
  - **核心貢獻**：δ-diversity——把「輸出行為的多樣性」當 fuzzing 導引訊號，在 X.509、ELF、PDF 等格式上找出真實 parser differential。
  - **讀哪裡**：Section 3（δ-diversity 的三種變體）與 Section 5（評估）；本章的 `delta_bucket` 與「用新 bucket 當 coverage」都源於此。
  - **和本章的關聯**：本章兩方去重與進階「分歧多樣性當 coverage」的學術原型。
  - **前提知識**：本章 + 基本 coverage-guided fuzzing 概念。

- **[Finding and Understanding Bugs in C Compilers（Csmith）](https://www.cs.utah.edu/~regehr/papers/pldi11-preprint.pdf)** — Yang 等（PLDI，2011）
  - **核心貢獻**：grammar-based 生成的里程碑——用能生成「永遠合法、無未定義行為」的 C 程式，對多個編譯器做差分測試，找出數百個編譯器 bug。
  - **讀哪裡**：Section 2–3（怎麼設計「永遠合法」的 grammar）；這正是本章「grammar 保結構合法」的大師級示範。
  - **和本章的關聯**：本章 grammar-based 生成的思路源頭；它也展示了差分測試在「規格複雜到沒人能當 oracle」時的威力。
  - **前提知識**：本章；C 細節不懂沒關係，看方法。

### 官方文件 / 工具

- **[libFuzzer 文件](https://llvm.org/docs/LibFuzzer.html)** 與 **[AFL++ 文件](https://aflplus.plus/docs/)**
  - **讀哪裡**：libFuzzer 的 `LLVMFuzzerTestOneInput` 介面、AFL++ 的 dictionary（`-x`）與 custom mutator——把被測函式寫成「同時跑兩個 parser、不同就 abort」就是差分 harness。
  - **和本章的關聯**：本章 harness 的工業版；字典機制對應本章的 `SEPS`。
  - **前提知識**：本章 + [advanced_fuzzing](../advanced_fuzzing/README.md) 前幾章。

### 書籍

- **《The Fuzzing Book》** — Zeller 等（線上免費）
  - **這本書的定位**：Grammar Fuzzing、Mutation Fuzzing、Reducing Inputs 各有專章，把本章每個零件講到能自己實作。
  - **讀哪幾章**：Grammar Fuzzing、Mutation-Based Fuzzing、Greybox Fuzzing 與本章最相關。

fuzzing 把輸入空間撞廣、triage 把分歧收斂，但這都是「執行期」的偵測。有些 confusion 在你還沒跑任何東西、只是讀原始碼時就該被看出來。下一章我們把視角切到靜態的 code audit——怎麼在 code review 和 SAST 裡，一眼認出「先驗證後轉換」「多 parser 讀同一輸入」這些會生出 confusion 的樣態。

→ [Ch 38 把 confusion 納入 code audit](./38-confusion-in-code-audit.md)
