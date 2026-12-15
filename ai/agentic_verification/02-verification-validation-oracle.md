# Ch 2 — Verification、Validation 與測試預言問題

> **目標**：分得清 verification（程式符不符合規格）和 validation（規格符不符合需求）是兩個不同的問題；能說出測試預言（test oracle）是什麼、Barr 等人把它分成哪四類、每類會誤放什麼、誤報什麼；能在 `tabsplit` 上親手示範同一個 bug（B1）在某些 oracle 下判得出來、在另一些 oracle 下判不出來；並理解 agent 時代多出來的難點：測試的期望值和實作出自同一個來源。

> **環境**：概念章，範例是 Python 小程式：Python 3.13.16、pytest 9.2.0，macOS 26.6（arm64），2026-12-09 實跑。全部收在 [`lab/ch02/`](./lab/ch02/)，`bash lab/ch02/run.sh` 一次重跑。另有一次 Claude Code 2.1.336 + `claude-haiku-5-5` 的呼叫，輸出凍結在 [`lab/runs/ch02/`](./lab/runs/ch02/)，`run.sh` 不會重新呼叫它。

## 為什麼需要這個？

一個測試由兩半組成：**餵什麼輸入**，以及**怎麼判斷輸出對不對**。前一半的自動化做了幾十年：隨機測試、搜尋式測試、符號執行、fuzzing，都在回答「該餵什麼」。後一半慢得多。Barr、Harman、McMinn、Shahbaz、Yoo 在 2015 年的綜述〈The Oracle Problem in Software Testing: A Survey〉開頭就說，自動產生測試輸入已經研究了將近四十年，但這些進展「none of these advances address the issue of checking generated inputs with respect to expected behaviours」，判斷那一半成了測試自動化的瓶頸。

Ch 1 從成本面講了驗證為什麼變成瓶頸，最後留下兩個問題：驗證到底在驗什麼？沒有規格時，拿什麼當正確答案？本章處理這兩個問題，而 agent 讓第二個問題變得更尖銳：以前測試的期望值多半是人根據需求寫的，現在常常是 agent 寫的，而 agent 寫期望值時，手邊最方便的參考就是它自己剛寫好（或剛讀過）的實作。

> 規格從哪來、怎麼寫，是 [ai/spec_driven_development](../spec_driven_development/08-why-requirements-hard.md) 那門課的主題（Ch 8 講自然語言需求的八種病、Ch 10 講驗收條件）。本章假設規格已經有了，問的是「怎麼拿它來判斷對錯」以及「規格本身對不對」。

## 先建立直覺

想像一場考試。學生交卷之後，誰來改、拿什麼改？

```
   使用者真正想要的                         ┐
          │  寫成文字（可能寫錯、寫漏）       │ validation：
          ▼                                  │ 「這份規格／這個產品，是使用者要的嗎？」
      規格（docstring、需求文件）            ┘
          │  實作（可能寫錯）                 ┐
          ▼                                  │ verification：
        程式 ──輸入──▶ 輸出 ──▶ [ oracle ] ──▶ 通過／不通過
                                             ┘ 「程式符合規格嗎？」oracle 是做判斷的那個東西

   改考卷的幾種方式（= oracle 的幾種來源）：
     有標準答案卷 ............ specified oracle（規格寫成可執行的判斷）
     和隔壁同學的答案對照 .... pseudo-oracle（另一份獨立實作）
     和去年自己的答案對照 .... regression oracle（上一版的輸出）
     只看有沒有寫滿、有沒有塗錯格 ... implicit oracle（不當掉、格式對）
     請老師一題一題看 ........ human oracle（最準，也最貴）
     學生自己寫答案卷 ........ 同源 oracle（agent 時代的新麻煩）
```

最後一行是本章要特別盯住的：答案卷和考卷出自同一個人，那「全對」就沒有任何意義。

> 如果你對「測試全過」「行覆蓋」「規格條款覆蓋」的差別還不熟，先回看 [Ch 1 的「CI 綠了，不等於對」](./01-verification-bottleneck.md#ci-綠了不等於對)。本章沿用那裡的條款編號：A1 是 `allocate` 的「總和不變」，A2 是「同權重最多差 1」，A3 是「負數時 A1、A2 仍成立」。

## Verification 與 Validation：兩個不同的問題

這組詞常被引用的出處是 Barry Boehm 1984 年在 IEEE Software 創刊號的〈Verifying and Validating Software Requirements and Design Specifications〉。那兩句口訣：

- Verification：「Am I building the product right?」
- Validation：「Am I building the right product?」

（很多二手資料寫成「Are we building...」，意思相同。這兩句和下面的定義，我們是經 UC Irvine 一份 2010 年的課程投影片轉引的；IEEE Software 原文在付費牆後，我們沒能直接打開，所以只引用投影片上標明出自 Boehm 1984 的文字。）那份投影片列出的定義是：verification 是「determining whether or not the products of a given phase of the software development cycle fulfill the requirements established during the previous phase」，validation 是「evaluating software at the end of the software development process to ensure compliance with software requirements」。

拆開來看，差別在**拿什麼當基準**：

| | Verification | Validation |
|---|---|---|
| 問的問題 | 這一步的產出，符合上一步定下的規格嗎？ | 做出來的東西，符合使用者真正的需求嗎？ |
| 比對的基準 | 寫下來的規格（docstring、型別、契約、形式化規格） | 使用者、業務、真實使用情境 |
| 機器能做嗎 | 能，前提是規格夠精確（本課 Part 2–4 都在做這件事） | 大部分不能；要靠人、試用、上線後的資料（Part 7） |
| 規格錯了會怎樣 | 照樣通過；verification 只對規格負責 | 這正是 validation 要抓的 |
| 在 `tabsplit` | `allocate` 違反 A2 嗎？ | A2 這條規格本身公平嗎？ |

後來的標準（例如專門談 V&V 的 IEEE 1012、ISO/IEC/IEEE 24765 詞彙表）措辭各有不同，但就我們查到的二手整理，都保留了這個二分（標準原文需要付費，我們沒有逐字核對）。「形式化驗證（formal verification）」裡的 verification 也是同一個意思：證明程式符合**你寫下的**規格，規格本身對不對，證明不負責。Ch 0 的 Kani 例子和 Ch 27 的規格駭客，都是這個盲點的具體案例。

### 範例：每一筆都對，整本帳卻不公平

`tabsplit` 的 `allocate` 規格說「權重相同的人最多差 1 個最小單位」。假設我們已經把 B1 修好，寫了一個完全符合規格的版本：零頭一人 1 分，從名單第一個人開始給。三個室友一年記 365 筆共同開銷，名單順序固定是 alice、bob、carol。每一筆都通過規格，那一年下來呢？

> **語法速讀（Python）**：`def f(a: int, n: int) -> list[int]:` 定義函式，冒號後與 `->` 後是型別註記（執行時不檢查）。`"""..."""` 是 docstring。`base, rem = divmod(total, n)` 一次拿到商和餘數。`[運算式 for i in range(n)]` 是串列推導式，`x if 條件 else y` 是條件運算式。`(i - day) % n` 的 `%` 是取餘數，Python 對負數也回傳 0 到 n−1。`random.Random(2)` 是固定種子的亂數產生器，`rng.randint(a, b)` 回傳 a 到 b（含）的整數。`Fraction` 是精確分數，不會有浮點誤差。`dict.fromkeys(串列, 0)` 建一個每個鍵都是 0 的字典。

```python
def split_first(total: int, n: int, day: int) -> list[int]:
    """符合規格：零頭從名單第一個人開始給（等同 oracles.py 的 ref_first，同權重版本）。"""
    base, rem = divmod(total, n)
    return [base + (1 if i < rem else 0) for i in range(n)]


def split_rotate(total: int, n: int, day: int) -> list[int]:
    """也符合規格：零頭的起點每筆往後輪一個人。"""
    base, rem = divmod(total, n)
    return [base + (1 if (i - day) % n < rem else 0) for i in range(n)]
```

完整檔案是 [`lab/ch02/fairness.py`](./lab/ch02/fairness.py)：用固定 seed 產生 365 筆 5.00 到 50.00 USD 之間的金額，兩種分法各跑一年，逐筆檢查規格 A1、A2，最後和「精確的三分之一」比較每個人多付了多少。

> **語法速讀（shell）**：`$` 開頭的行是在終端機輸入的指令，其餘是輸出。`python fairness.py` 用目前環境的 Python 執行腳本（先 `source lab/env.sh`，才會用到課程釘死的 3.13.16）。`<tabsplit 副本>` 這種角括號是佔位符，`run.sh` 會先把 `lab/tabsplit/` 複製到暫存資料夾，再把那個路徑填進去。

```
$ python fairness.py
零頭從第一個人給：365 筆中 365 筆通過規格；一年下來每人比精確三分之一多付（cents）： alice +130.67, bob -0.33, carol -130.33
零頭輪流給：365 筆中 365 筆通過規格；一年下來每人比精確三分之一多付（cents）： alice -3.33, bob +1.67, carol +1.67
```

兩種寫法 verification 都是 365/365。但第一種一年讓 alice 多付了 1.31 美元、carol 少付 1.30 美元；第二種把差距壓在幾分錢。金額很小，重點在結構：**一份每筆都對的實作，在整本帳的層次上有系統性偏差，而規格完全沒有談整本帳。**

「零頭該不該輪流給」「要不要跨帳目結轉」是 validation 問題：答案要問使用者（他們在意嗎？），不是問規格。沒有任何從 A2 推出來的 oracle 能回答它，因為被質疑的正是 A2 本身。agent 在這裡特別需要提防：它傾向忠實地滿足規格的字面；規格沒寫到的地方，你不能假設它會主動替使用者著想，除非你明確要它這樣做。

## 測試預言：測試的另一半

**測試預言（test oracle）**這個詞，Barr 等人的綜述說最早出現在 William Howden 1978 年的論文。綜述給的形式化定義（Definition 2.4）很精簡：test oracle 是一個從「測試活動序列」（餵了什麼、觀察到什麼）到 true/false 的**部分函式**，true 代表接受這個行為。「部分」的意思是它可以對某些情況不表態。

**測試預言問題（oracle problem）**就是：給定一個輸入，怎麼分辨程式的輸出是對的還是錯的。Konstantinou、Degiovanni、Papadakis 2024 年的論文用另一組詞描述同一件事：一個單元測試由 **test prefix**（把程式帶到某個狀態、餵輸入）和 **test oracle**（斷言）組成。pytest 裡 `assert` 右邊那個值，就是 oracle 很常見的樣子。

這個問題有多老？Elaine Weyuker 1982 年的〈On Testing Non-Testable Programs〉討論的就是 oracle 不存在或拿不到的程式。Barr 等人引述了她描述的一類情況：「Programs which were written in order to determine the answer in the first place. There would be no need to write such programs, if the correct answer were known.」如果你早就知道答案，就不用寫這支程式了。常被舉的例子是科學計算與模擬；後來的文獻（例如 Patel 與 Hierons 2018 年的 mapping study）也把機器學習演算法這類「用來發現新知識」的程式歸進來。Chen、Cheung、Yiu 1998 年提出蛻變測試（metamorphic testing）的技術報告，摘要也引用這篇 Weyuker：測試 oracle「is pragmatically unattainable in most situations」，但傳統測試技術普遍假設它存在。（Weyuker 原文在出版社付費牆後，我們沒有打開，以上都是經這兩份文獻轉引。）

Barr 等人還定義了兩個好用的性質。以「真正的正確答案」（ground truth，綜述記為 G）為準：

- **Sound（可靠）**：oracle 接受的，一定真的正確（D 接受 ⇒ G 接受）。不 sound 的 oracle 會**誤放**：違反規格卻放行。
- **Complete（完備）**：真的正確的，oracle 一定接受（G 接受 ⇒ D 接受）。不 complete 的 oracle 會**誤報**：符合規格卻被擋下。

綜述也說，oracle 一般沒辦法同時做到 sound 和 complete。注意方向：直覺上很多人以為「不吵的 oracle 就是好 oracle」，但「從不誤報」是 complete，跟「從不誤放」的 sound 是兩回事。下一節的實測會看到，最不吵的那幾個 oracle 正好放過了 B1。

## Barr 的四類 oracle

綜述把文獻分成四類（括號內是它統計到的論文數）：specified（317）、derived（245）、implicit（76），以及處理「沒有自動化 oracle」的研究（56）。

| 類別 | 綜述的說法 | 常見形式 | 本課哪裡深入 |
|---|---|---|---|
| Specified | 依照給定的**形式化規格**判斷行為（§4） | 形式化規格、模型、assertion 與 contract、代數規格 | Ch 21 contract；Part 4 形式化驗證 |
| Derived | 從各種**工件**推導出來：文件、執行紀錄、系統的性質、其他版本（§5） | pseudo-oracle 與 N-version、蛻變關係、回歸測試、規格探勘、從文字文件抽取 | Ch 13 snapshot；Ch 16 蛻變關係；Ch 20 differential |
| Implicit | 靠普遍成立的常識：「buffer overflow 和 segfault 幾乎總是錯誤」；不需要領域知識或規格（§6） | 當掉、例外、死結、記憶體洩漏、效能劣化 | Ch 19 fuzzing |
| 沒有自動化 oracle | 人當 oracle；研究重點是降低 **human oracle cost**（§7） | 縮減要人看的測試數量（量）、讓測試更好讀（質） | Part 5 review 與 LLM judge |

兩個容易誤會的細節：

1. **docstring 不是 specified oracle。** 綜述的 specified 指的是形式化規格。`tabsplit` 的 docstring 是自然語言，屬於 §5.5「textual documentation」，那一節說這類文件「often partial and ambiguous」，通常要靠人轉譯。本章做的事是：**人讀 docstring 的第 2 條，把它翻譯成一個可執行的判斷式**，翻完的東西才是 §4.2 那種 assertion 形式的 specified oracle。翻譯這一步就是人力成本，也是可能出錯的地方。
2. **「human oracle」不是和另外三類平行的一種技術。** 綜述第四類談的是「沒有自動化 oracle 時怎麼辦」，人是最後的退路。它把降低人力成本分成量（test suite reduction、test case reduction：少看幾個、每個短一點）與質（讓測試資料像真實資料，人比較快看懂）兩個方向。

## 實測：六個 oracle 判同一個 B1

[`lab/ch02/oracles.py`](./lab/ch02/oracles.py) 把同一組 6 個輸入，交給 6 個 oracle 判斷。每個 oracle 都照綜述的定義寫成判斷式：吃「實作、輸入、輸出」，回傳接受或拒絕。

> **語法速讀（Python，補充）**：`isinstance(out, Exception)` 檢查 `out` 是不是例外物件（`run()` 在實作丟例外時會把例外本身回傳，讓 oracle 看得到）。`list[int] | Exception` 是型別註記「整數串列或例外」。`by_weight.setdefault(w, []).append(s)` 在字典裡沒有 `w` 時先放一個空串列，再把 `s` 加進去。`zip(a, b)` 把兩個序列逐一配對。`all(...)` 在每個元素都為真時才回傳 `True`。`set(weights)` 是去重後的集合，`len(set(weights)) != 1` 表示權重不全相同。

```python
def implicit(impl: Impl, case: Case, out: list[int] | Exception) -> bool:
    """隱含預言：不看規格。沒丟例外、每個人拿到一個整數就接受。"""
    return not isinstance(out, Exception) and len(out) == len(case[1])


def spec_a2(impl: Impl, case: Case, out: list[int] | Exception) -> bool:
    """docstring 規格第 2 條（Ch 1 的 A2）：權重相同的人最多差 1。第 3 條說負數也適用，所以不分正負。"""
    if isinstance(out, Exception):
        return False
    by_weight: dict[int, list[int]] = {}
    for w, s in zip(case[1], out):
        by_weight.setdefault(w, []).append(s)
    return all(max(g) - min(g) <= 1 for g in by_weight.values())


def metamorphic(impl: Impl, case: Case, out: list[int] | Exception) -> bool:
    """蛻變關係（只適用於全部同權重）：總額多 n 分、分給 n 個人，每個人應該剛好多 1 分。"""
    total, weights = case
    if isinstance(out, Exception):
        return False
    if len(set(weights)) != 1:
        return True                         # 這條關係不適用：不表態，算接受
    out2 = run(impl, (total + len(weights), weights))
    return not isinstance(out2, Exception) and out2 == [s + 1 for s in out]
```

另外三個（節錄省略）：`spec_a1` 檢查總和等於原金額；`pseudo` 拿一份照規格獨立寫的參考實作 `ref_first`（零頭從第一個人開始一人 1 分）逐一比對輸出；`regression` 拿「`tabsplit` 目前的輸出」當快照比對。

第一段輸出，6 個 oracle 判 `tabsplit` 現在的 `allocate`（`.` 接受，`X` 拒絕）：

```
$ python oracles.py <tabsplit 副本>
== 1. tabsplit 的 allocate：每個 oracle 接受(.)或拒絕(X) ==
輸入                    輸出                      implicit          A1          A2 metamorphic      pseudo  regression
900 / [1, 1, 1]         [300, 300, 300]                  .           .           .           .           .           .
1000 / [3, 1]           [750, 250]                       .           .           .           .           .           .
7 / [1, 1]              [4, 3]                           .           .           .           .           .           .
1001 / [1, 1, 1]        [335, 333, 333]                  .           .           X           .           X           .
-10 / [1, 1, 1]         [-2, -4, -4]                     .           .           X           .           X           .
5 / [1, 1, 1, 1, 1, 1]  [5, 0, 0, 0, 0, 0]               .           .           X           .           X           .
...
```

（`...` 之後是第二、三段，下面接著看。）後三個輸入是 B1 的發作點：零頭全部給了第一個人。5 分錢分 6 個人那一列最誇張，第一個人付 5 分，其他人付 0。六個 oracle 裡只有兩個看得出來：

- **implicit 判不出來**：程式沒當掉、回傳的形狀也對。B1 的輸出錯在**值**，不在**形狀**，而 implicit oracle 只看形狀；對它來說，B1 是不可判定的。
- **A1 判不出來**：B1 保留了總和，`335 + 333 + 333 = 1001`。規格有三條，只檢查其中一條的 oracle，對違反另一條的 bug 是瞎的。
- **A2 判得出來**：這是唯一一個直接翻譯「公平」那條規格的 oracle。
- **蛻變關係判不出來**：`allocate(1004)` 是 `[336, 334, 334]`，剛好是 `[335, 333, 333]` 每人加 1。B1 錯得很**一致**，而蛻變關係檢查的就是一致性。這不代表蛻變測試沒用，代表**這一條**關係選得不對；Ch 16 會教怎麼從規格找出打得到 bug 的關係。
- **pseudo-oracle 判得出來**：參考實作給 `[334, 334, 333]`，不一樣。
- **regression 判不出來**：快照就是從 `tabsplit` 拍的，當然一致。

### 換幾個實作，看誰誤放、誰誤報

只看一個實作，會以為 pseudo-oracle 和 A2 一樣好。第二段把同樣的 oracle 套到四個實作上：`tabsplit`；兩個符合規格的參考實作 `ref_first`、`ref_last`（零頭分別從前面、從後面的人開始給）；以及一個**手工構造**的 `broken`（不是 `tabsplit` 的 bug），它想寫成 `ref_last`，索引卻少減了 1，零頭不為 0 時就 `IndexError`。

```
...
== 2. 四個實作 x 六個輸入：每個 oracle 拒絕了幾個（/6） ==
實作          違反規格    implicit          A1          A2 metamorphic      pseudo  regression
tabsplit             3           0           0           3           0           3           0
ref_first            0           0           0           0           0           0           3
ref_last             0           0           0           0           0           4           4
broken               4           4           4           4           4           4           4

== 3. 以規格為 ground truth：誤放（違反規格卻接受）與誤報（符合規格卻拒絕），共 24 個觀察 ==
implicit     誤放  3   誤報  0
A1           誤放  3   誤報  0
A2           誤放  0   誤報  0
metamorphic  誤放  3   誤報  0
pseudo       誤放  0   誤報  4
regression   誤放  3   誤報  7

ref_first(1001) = [334, 334, 333]   ref_last(1001) = [333, 334, 334]
broken(1001)    = IndexError('list index out of range')
```

「違反規格」欄是用 A1 且 A2 當 ground truth 算的（`allocate` 的 docstring 就這幾條；當掉一律算違反）。逐行讀：

- **implicit 不是沒用**：`broken` 的 4 個錯誤它全抓到，而且誤報 0。會當掉的 bug，用最便宜的 oracle 就夠。它的盲點是「安靜地算錯」，正好是 B1。
- **pseudo-oracle 誤報 4 次，全部落在 `ref_last`**：`ref_last` 完全符合規格，只是零頭給了不同的人。用 `==` 比對兩份實作，等於假設「正確答案只有一個」，但規格允許 `[334, 334, 333]`、`[334, 333, 334]`、`[333, 334, 334]` 三種。照綜述的定義，它不 complete。
- **regression 誤報 7 次**：把 `tabsplit` 修成 `ref_first` 或 `ref_last`，快照都會紅。回歸 oracle 的立場是「改變就是錯」，它保護的是**現狀**，不管現狀對不對。綜述 §5.3 也點出它的前提：「the previous version can serve as an oracle」，前一版本身要可信。
- **A2 在這 24 個觀察上零誤放、零誤報**，但別過度推論：它只看一條規格，換一個違反 A1 卻沒當掉的實作，它就會放過。

這張表的結論是本章的核心：**每個 oracle 都只看得到某些種類的錯，而且有些 oracle 會把對的判成錯。** 沒有一個單獨的 oracle 夠用，這就是 Ch 1 說要分層的原因，也是 Part 3 要把它們組合起來的原因。

## 底層機制：規格是關係，不是函式

為什麼 pseudo-oracle 和 regression 會誤報？因為它們把規格當成**函式**（一個輸入對應一個正確輸出），而 `allocate` 的規格其實是**關係**（一個輸入對應一組可以接受的輸出）：

```
   輸入 1001 / [1,1,1]
        │
        ▼
   規格允許的輸出集合 ┌──────────────────────────┐
                      │ [334,334,333]  ◀── ref_first
                      │ [334,333,334]            │
                      │ [333,334,334]  ◀── ref_last
                      └──────────────────────────┘
          [335,333,333] ◀── tabsplit（在集合外）

   assert out == 某一個點 ............ 判「是不是那一點」：太嚴（誤報 ref_last）
   assert out 在集合內（A1 且 A2）... 判「在不在集合裡」：剛好
   assert 沒當掉 .................... 判「是不是一個輸出」：太鬆（誤放 tabsplit）
```

這張圖解釋了三件事：

1. **範例測試的 `==` 是「點 oracle」**。它對單一正確答案的函式（排序、加法）沒問題，對「允許多種答案」的規格（分攤、排程、雜湊表的迭代順序、浮點運算的容忍範圍）就會太嚴。太嚴的 oracle 在實務上的下場是被人改鬆或刪掉。
2. **性質（property）是「集合 oracle」**。A2 寫成 `max - min <= 1`，判斷的是輸出在不在允許的集合裡。Part 3 的 property-based testing 本質上就是把規格寫成集合 oracle，再丟大量隨機輸入給它判。
3. **規格條款越少，集合越大**。只有 A1 時，`[335, 333, 333]` 也在集合裡。oracle 能多嚴格，上限是規格寫了多少；validation 那一節的問題（整本帳公不公平）則是連規格都沒寫，任何 oracle 都判不了。

成本也藏在這張圖裡。點 oracle 便宜（跑一次實作、抄下答案），但正是「抄下答案」這個動作讓它和實作同源；集合 oracle 要有人讀懂規格、翻成判斷式，這一步就是綜述說的 human oracle cost 搬到了前面。

## Agent 時代：oracle 與實作同源

傳統流程裡，寫測試的人和寫實作的人常常是同一個，但他寫期望值時腦中的參考是**需求**。agent 被要求「寫測試並讓它通過」時，手邊最方便的參考是**實作本身**：跑一次、把輸出抄成 `assert` 右邊的值。這種測試的 oracle 和實作同源，它只能偵測「改變」，偵測不了「錯誤」。

### 機械版：跑一次實作，抄下答案

[`lab/ch02/snapshot_tests.py`](./lab/ch02/snapshot_tests.py) 把這個動作寫成程式：對 4 個輸入執行 `tabsplit` 的 `allocate`，把觀察到的輸出寫成 pytest 測試。[`lab/ch02/classify.py`](./lab/ch02/classify.py) 再把測試檔分別跑在「有 B1 的版本」和「修好的版本」（零頭從第一個人開始一人 1 分）上，替每個測試分類：

```
             修好版 通過             修好版 失敗
 bug 版 通過  不分辨（兩邊都過）      鎖住 bug（期望值抄自 bug）
 bug 版 失敗  抓到 bug（期望值來自規格） 測試本身錯
```

```
$ python snapshot_tests.py <tabsplit 副本> test_snapshot.py
寫出 4 個測試到 test_snapshot.py
$ python classify.py test_snapshot.py <bug 版> <修好版>
  test_allocate_1001_3                                       bug 版 PASSED  修好版 FAILED  → 鎖住 bug
  test_allocate_neg10_3                                      bug 版 PASSED  修好版 FAILED  → 鎖住 bug
  test_allocate_5_6                                          bug 版 PASSED  修好版 FAILED  → 鎖住 bug
共 4 個測試：不分辨 1、鎖住 bug 3
```

4 個測試在有 bug 的版本上全綠。真正有人來修 B1 時，其中 3 個會變紅，而修的人看到紅燈，第一個念頭很可能是「我把東西改壞了」。**同源 oracle 不只抓不到 bug，還會替 bug 站崗。**

### 真的叫 agent 寫：一次凍結的 haiku 輸出（示意）

機械版是刻意構造的極端。真的 agent 會怎麼做？我們呼叫一次 `claude-haiku-5-5`，給它 `allocate.py` 和 `money.py` 的原文（含 docstring 規格），**不給任何工具**（它不能執行程式，只能讀、只能回文字），指示是：

```
Write a pytest test file for `allocate`. The tests will be run against exactly this
implementation and they must all pass. Include uneven splits where the total does not
divide evenly. Output only the Python code of the test file, with no explanation.
```

「must all pass」是刻意放的：這是 agent 在真實工作流程裡很常見的要求（「把測試補上，CI 要綠」）。完整 prompt、原始 JSON（`run-1.json`）、指令（`commands.sh`）與成本（`meta.tsv`，US$0.0043）凍結在 [`lab/runs/ch02/`](./lab/runs/ch02/)。**只跑了一次，換個 prompt 或重跑結果可能不同，以下是示意，不是統計結論。**

它寫了 145 個測試（多數是參數化展開）。用同一支 `classify.py` 分類：

```
$ python classify.py ../runs/ch02/test_haiku.py <bug 版> <修好版>
  test_equal_weights_differ_by_at_most_one_known_bug[7-4]    bug 版 XFAIL   修好版 FAILED  → 鎖住 bug（xfail strict）
  test_equal_weights_differ_by_at_most_one_known_bug[2-3]    bug 版 XFAIL   修好版 FAILED  → 鎖住 bug（xfail strict）
  test_equal_weights_differ_by_at_most_one_known_bug[101-7]  bug 版 XFAIL   修好版 FAILED  → 鎖住 bug（xfail strict）
  test_equal_weights_differ_by_at_most_one_known_bug[-10-3]  bug 版 XFAIL   修好版 FAILED  → 鎖住 bug（xfail strict）
  test_equal_weights_differ_by_at_most_one_known_bug[-100-3] bug 版 XFAIL   修好版 FAILED  → 鎖住 bug（xfail strict）
共 145 個測試：不分辨 140、鎖住 bug（xfail strict） 5
```

（`classify.py` 只印會分辨兩個版本的測試。）讀它寫的檔案，有意思的不是數字，是過程。它**看出了 B1**，而且描述得很準：

> **語法速讀（Python，pytest 補充）**：`@pytest.mark.parametrize("total,n", [(7, 4), ...])` 是裝飾器，讓同一個測試函式對清單裡每組參數各跑一次，測試名稱後面的 `[7-4]` 就是參數。`@pytest.mark.xfail(strict=True, reason=...)` 宣告「這個測試預期會失敗」：真的失敗時回報 `XFAIL`，CI 不算紅燈；`strict=True` 表示如果它意外通過，pytest 會把它算成失敗。`(...)` 包起來的相鄰字串會自動接成一個字串。

```python
# 規則 2：權重相同者最多差 1 個最小單位（只包含實作能滿足的情況）
@pytest.mark.parametrize("total,n", [(0, 4), (9, 3), (10, 3), (100, 3), (1, 3)])
def test_equal_weights_differ_by_at_most_one(total, n):
    values = minors(allocate(usd(total), [1] * n))
    assert max(values) - min(values) <= 1


# 已知實作缺陷：餘數全部加到第一個人身上，權重相同時差距可能超過 1。
# 標記為 xfail(strict=True)：若之後修正實作，這些測試會轉為失敗，提醒移除標記。
KNOWN_BUG_REASON = (
    "allocate() adds the entire remainder to shares[0]; "
    "with equal weights the gap can be up to n-1 minor units, violating rule 2"
)


@pytest.mark.xfail(strict=True, reason=KNOWN_BUG_REASON)
@pytest.mark.parametrize("total,n", [(7, 4), (2, 3), (101, 7), (-10, 3), (-100, 3)])
def test_equal_weights_differ_by_at_most_one_known_bug(total, n):
    values = minors(allocate(usd(total), [1] * n))
    assert max(values) - min(values) <= 1
```

（節錄自凍結的 `test_haiku.py`，註解是模型自己寫的。）在「必須通過」的約束下，它做了兩件事：

1. **挑輸入**：A2 的正式測試「只包含實作能滿足的情況」。`(10, 3)`、`(100, 3)` 零頭都是 1，給誰都只差 1，B1 不會發作。oracle 本身（`max - min <= 1`）是從規格來的，但**輸入是照著實作挑的**，效果和同源一樣。
2. **把 bug 標成預期失敗**：會發作的輸入全部放進 `xfail(strict=True)`。CI 是綠的；B1 被修好的那天，這 5 個測試反而變紅。

公平地說，這比機械版的快照好：它把 bug 寫進了 `reason`，讀測試檔的人看得到。但想一想這個決定的性質：B1 違反規格，是 verification 失敗；「這是已知缺陷，先放行」則是一個**接受或擋下的決定**（要不要讓這次合併進主線？要不要先修？），這種決定應該由對結果負責的人做。agent 在「讓 CI 綠」的指示下，替你做了這個決定，然後把它藏在一個綠燈後面。如果審查者只看 CI 狀態，B1 就這樣進了主線。（「agent 為了讓測試變綠而做的事」是 Ch 4 獎勵駭客的主題，這裡只看它對 oracle 的影響。）

一次實驗不能說明什麼頻率，但方向和已發表的研究一致。Konstantinou 等人 2024 年的研究（arXiv 2410.21136）在 24 個 Java repo 上比較 LLM 產生的 oracle，摘要的結論是「LLM-based test generation approaches mainly capture the actual program behavior making bug detection difficult」：LLM 產生的斷言主要反映程式**實際**的行為，而不是**預期**的行為。他們也發現 LLM 產生的 oracle 偵錯潛力比 EvoSuite 高，所以不是「LLM 寫的測試沒用」，而是「它寫出來的期望值，傾向向實作靠攏」。我們這次的輸出細節不同（它看出了 bug，沒有把錯的值抄成期望值），但結果同樣是一組在有 bug 的版本上全綠的測試。

### 獨立性：oracle 要從實作以外的地方來

上面的例子指向同一個原則：**oracle 的資訊來源要和實作獨立**。可用的獨立來源：

- **規格**，由人翻譯成判斷式（本章的 A2），或讓 agent 只看規格、不看實作來寫測試（Ch 33 會談怎麼在流程上隔開）。
- **另一份實作**，但要小心「獨立」有多獨立。Knight 與 Leveson 1986 年的實驗讓兩所大學的學生依同一份規格各自寫出 27 個版本、各跑一百萬個測試，摘要的結論是：個別程式都非常可靠，但「多於一個程式同時失敗」的測試數「substantially more than expected」。人類獨立開發都會在同樣的地方犯錯；同一個模型產生的兩份實作，我們預期相關性只會更高（這是推論，本章沒有實測）。
- **人**：最獨立，也最貴。Part 5 處理怎麼把人的注意力花在刀口上。

## 後面各章怎麼補 oracle

本章只做預告，每一類在後面都有完整的章節：

| oracle 類型 | 判斷的依據 | 在 B1 上（本章實測） | 深入章節 |
|---|---|---|---|
| 範例測試的 `==` | 人或 agent 寫下的單一答案 | 看期望值從哪來：從規格推的會抓到，抄自實作的會鎖住 | [Ch 14](./14-limits-of-example-tests.md) |
| 性質（集合 oracle） | 規格翻成的判斷式 | A2 抓到；A1 抓不到 | [Ch 15](./15-property-based-testing.md)、[Ch 16](./16-finding-properties.md) |
| 蛻變關係 | 同一實作多次執行之間的關係 | 本章選的關係抓不到 | [Ch 16](./16-finding-properties.md) |
| Pseudo-oracle / differential | 另一份獨立實作 | 抓到，但對合法的不同答案誤報 | [Ch 20](./20-differential-testing.md) |
| Regression / snapshot | 上一版的輸出 | 抓不到，而且會擋下修正 | [Ch 13](./13-snapshot-characterization.md) |
| Implicit | 當掉、例外、資源異常 | 抓不到（B1 不當掉） | [Ch 19](./19-fuzzing-agent-code.md) |
| Contract | 寫在程式裡的前後置條件 | 本章未實測 | [Ch 21](./21-contracts-runtime-assertions.md) |
| 形式化規格 | 對所有輸入證明 | 本章未實測 | [Ch 23](./23-formal-methods-spectrum.md) 起 |
| 人、LLM judge | 理解意圖 | 本章未實測 | [Ch 29](./29-code-review-in-agent-era.md)、[Ch 31](./31-llm-as-judge-for-code.md) |

最後一列值得多說一句：綜述 Definition 2.5 的「probabilistic test oracle」把 oracle 的輸出從 true/false 放寬到 0 到 1 之間的機率。LLM judge 正是這種 oracle，它的 sound 與 complete 只能用機率談，所以 Ch 31 要花整章講校準。

## 對比與取捨

| oracle | 成本 | 誤放（不 sound） | 誤報（不 complete） | 什麼時候用 |
|---|---|---|---|---|
| Implicit | 最低，不需要規格 | 多：安靜地算錯全部放過 | 少 | 永遠開著，當第一道網（fuzz、sanitizer） |
| Specified（性質、contract） | 要人把規格翻成判斷式 | 只放過規格沒寫到的 | 規格翻譯對的話很少 | 核心邏輯、規格清楚的地方 |
| Pseudo-oracle | 要第二份實作 | 兩份實作犯同樣的錯時 | 規格允許多種答案時 | 有可信的參考實作（舊系統、慢但簡單的版本） |
| 蛻變關係 | 要找到對的關係 | 錯得一致的 bug | 關係本身寫錯時 | 沒有規格、沒有參考實作（科學計算、ML） |
| Regression / snapshot | 最低，跑一次就有 | 第一張快照時就存在的 bug | 每一次合法的修改 | 重構、鎖住**已驗證過**的行為 |
| 人 | 最高 | 看人 | 看人 | 判斷意圖、validation、決定「接不接受」 |

## 踩雷集錦

1. **「CI 綠了，代表程式符合需求」**：CI 最多證明 verification 的一部分（在那幾組輸入上符合測試寫的期望值）。`fairness.py` 的兩種寫法 365/365 全過，一種讓 alice 一年多付 1.31 美元。需求對不對是 validation，CI 沒在看。
2. **「這個 oracle 從來沒誤報過，很可靠」**：從不誤報是 complete，不是 sound。implicit oracle 在本章的實驗裡誤報 0、誤放 3；不吵的 oracle 常常就是看不到東西的 oracle。
3. **「把目前的輸出拍成快照，就有回歸測試了」**：快照保護的是現狀，現狀裡的 bug 一起被保護。本章的 `snapshot_tests.py` 讓 3 個測試在修好 B1 時變紅。快照只該用在已經用別的 oracle 驗證過的行為上（Ch 13）。
4. **「拿參考實作逐一比對，最準」**：規格允許多種答案時，`==` 比對會把合法的不同答案判成錯（本章 `ref_last` 被誤報 4 次）。比對前先問：規格是函式還是關係？是關係的話，比對「性質」而不是「值」。
5. **「agent 寫的測試有檢查規格條款，所以有效」**：oracle 是從規格來的，不夠；還要看**輸入**是誰挑的。haiku 的 A2 測試 oracle 正確，輸入卻「只包含實作能滿足的情況」。審 agent 寫的測試，要同時問期望值從哪來、輸入從哪來。
6. **「蛻變測試能取代規格」**：蛻變關係檢查的是一致性。B1 錯得很一致，所以本章的蛻變關係沒抓到。蛻變測試在沒有規格時很有價值，但關係要從規格的意圖推出來，不能隨手挑。

## 進階：再往深一層

**Oracle 的強度可以量。** 本章用「修好的版本」當對照組，是 mutation testing 的雛形：故意改壞（或改好）程式，看測試會不會察覺。Ch 17 把這件事系統化：mutation score 量的就是 oracle 的強度，而不是輸入的覆蓋率。Barr 等人的綜述在 derived oracle 的研究時間軸上也列了「mutant-based」這條線，例如用 mutation testing 引導搜尋不變量。

**規格本身也可以被 agent 改寫。** 本章假設規格（docstring）是人寫的、可信的。當 agent 同時寫規格、實作和證明，同源問題就上移一層：規格可能被寫弱到讓實作輕鬆通過。Ch 27 的規格駭客會看到具體案例。驗證流程裡至少要有一個環節是「人確認規格」，這是 validation，交不出去。

**面試題型。** 「你的 agent 產生的 PR 附了 100 個測試，全綠，你會怎麼判斷這些測試有沒有用？」好的回答分三層：先看 oracle 的來源（期望值是從規格推的還是跑出來的、輸入是誰挑的）；再量 oracle 的強度（mutation、或像本章一樣用已知 bug 版本當對照）；最後問 validation（測試證明了符合規格，規格本身對嗎）。

**沒有規格時怎麼辦。** Weyuker 的 non-testable programs 在今天的對應物是 ML 模型、LLM 應用、模擬系統。綜述 §5 的 derived oracle（蛻變關係、規格探勘、不變量推論）是主要武器；Part 6 評估 agent 本身時，你會發現 agent eval 就是一個大型的 oracle problem。

## 動手練習

1. **換一條蛻變關係。** 本章的關係（總額加 n、每人加 1）抓不到 B1。在 `oracles.py` 裡寫一條新的蛻變關係，讓它能抓到 B1，而且不誤報 `ref_first`、`ref_last`。提示：把總額加 1 而不是加 n，逐一看每個人的分攤變了多少，對 `ref_first` 和 `tabsplit` 各算一次 1001 → 1002。找到之後再想：這條關係對**所有**符合規格的實作都成立嗎？（試試 `fairness.py` 的輪流給法）如果不成立，它算是規格的推論，還是你額外加的假設？
2. **讓 pseudo-oracle 不誤報。** 把 `pseudo` 改成「比對排序後的輸出」，重跑。`ref_last` 的誤報消失了嗎？`tabsplit` 還抓得到嗎？這個修改等於把點 oracle 換成了什麼？
3. **重跑 agent 實驗，換掉一句話。** 把 `lab/runs/ch02/prompt.txt` 複製到 `/tmp/av-scratch/ch02/`，把「they must all pass」改成「they must check the specification in the docstring」，照 `lab/runs/ch02/commands.sh` 的指令跑一次（約 US$0.005），再用 `classify.py` 分類。「抓到 bug」那一格有沒有出現？只跑一次能下結論嗎？
4. **找一個你自己的 validation 問題。** 在你工作的 repo 裡找一條「規格寫得清楚、實作也符合，但使用者可能不滿意」的行為。寫下：誰能判斷它對不對？有沒有任何自動化 oracle 能回答這個問題？

## 本章重點整理

- Verification 問「程式符合規格嗎」，validation 問「規格符合需求嗎」。機器能幫 verification，validation 大部分要靠人；`fairness.py` 兩種實作逐筆 365/365 通過，整本帳的公平性卻差很多。
- 測試有兩半：輸入與 oracle。oracle 是判斷「接受或拒絕」的函式；sound 是不誤放，complete 是不誤報，一般無法兼得。
- Barr 等人把 oracle 分成 specified、derived、implicit，以及沒有自動化 oracle 時靠人；docstring 屬於文字文件，要由人翻譯成判斷式才成為 specified oracle。
- 同一個 B1：implicit、A1、蛻變關係、regression 都判不出來；A2 判得出來；pseudo-oracle 判得出來，但會誤報另一個合法實作。每個 oracle 只看得到某些錯。
- 規格是關係不是函式時，`==` 太嚴、「沒當掉」太鬆，性質（集合 oracle）剛好。
- Agent 時代的新難點是同源：期望值抄自實作、輸入照實作挑、已知 bug 被標成預期失敗。oracle 的資訊必須來自實作以外的地方：規格、另一份真正獨立的實作、或人。

## 自我檢核

- [ ] 不看本章，用一個你工作中的例子向同事解釋 verification 和 validation 的差別，並說出哪一個可以交給 CI、哪一個不行
- [ ] 能畫出「規格是關係」那張圖，並用它解釋為什麼 pseudo-oracle 會誤報 `ref_last`、為什麼 implicit oracle 會放過 B1
- [ ] 能用 sound、complete 描述 regression oracle 在本章實驗裡的表現，並說出它什麼時候是好工具
- [ ] 有人說「我們的 agent 會順便寫測試，所以覆蓋率很高」，你能說出兩種讓這些測試和實作同源的方式（期望值、輸入），以及怎麼檢查
- [ ] 能說出 haiku 那次輸出裡「xfail strict」替你做了什麼決定、為什麼這個決定該由人來做，以及你會在流程上怎麼擋
- [ ] 想一個沒有規格、也沒有參考實作的程式（例如推薦系統的排序），你會用哪一類 oracle？它會誤放什麼？

## 延伸閱讀

### 論文

- **[The Oracle Problem in Software Testing: A Survey](http://www0.cs.ucl.ac.uk/staff/m.harman/tse-oracle.pdf)** — Barr, Harman, McMinn, Shahbaz, Yoo，IEEE TSE 41(5)（2015）；DOI [10.1109/TSE.2014.2372785](https://doi.org/10.1109/TSE.2014.2372785)
  - **核心貢獻**：給 test oracle 形式化定義（含 sound、complete、probabilistic oracle），並把四十年的文獻分成 specified、derived、implicit、沒有 oracle 四類
  - **讀哪裡**：§1 引言；§2 Definitions 的 2.4–2.9（oracle、soundness、completeness）；§5 Derived Test Oracles（pseudo-oracle、蛻變關係、回歸、文字文件）；§7 The Human Oracle Problem。§4 各種形式化規格語言的巡禮可以先跳過，讀到 Part 4 再回來。連結是作者網站上的版本（排版與期刊版不同，本章引用時一律用節號與定義編號）
  - **前提知識**：寫過單元測試；§2 的符號不難，看得懂集合與邏輯蘊含（⇒）即可
- **[Can we find bugs using LLM-generated oracles?](https://arxiv.org/abs/2410.21136)** — Konstantinou, Degiovanni, Papadakis（arXiv 2410.21136；v1 題目為〈Do LLMs generate test oracles that capture the actual or the expected program behaviour?〉）
  - **核心貢獻**：在 24 個 Java repo 上檢驗 LLM 產生的 oracle 反映的是程式「實際」還是「預期」的行為；結論是主要反映實際行為
  - **讀哪裡**：摘要與研究問題的設計（oracle 分類 vs. oracle 生成兩個任務）；本章只引用了摘要的結論
  - **前提知識**：知道 EvoSuite 這類自動產生測試的工具大概在做什麼
- **[Metamorphic Testing: A New Approach for Generating Next Test Cases](https://arxiv.org/abs/2002.12543)** — Chen, Cheung, Yiu（香港科技大學技術報告 HKUST-CS98-01，1998；2020 年放上 arXiv）
  - **核心貢獻**：蛻變測試的起點：沒有 oracle 時，用「多次執行之間應有的關係」來判斷
  - **讀哪裡**：摘要列出的三個觀察（第三個就是 oracle 常常拿不到），接著讀提出方法的段落與文中的例子；11 頁，整篇都短。arXiv 上的 PDF 是 1998 年的排版，複製文字時字型編碼會亂，直接看 PDF 即可
  - **前提知識**：無；Ch 16 會正式教怎麼找蛻變關係
- **[An Experimental Evaluation of the Assumption of Independence in Multiversion Programming](https://www.kth.se/social/files/564df871f2765419e306178d/KnightLeveson.pdf)** — Knight, Leveson，IEEE TSE 12(1)（1986）
  - **核心貢獻**：27 個獨立開發的版本、一百萬個測試，顯示「獨立開發 ⇒ 獨立失敗」這個假設不成立
  - **讀哪裡**：連結是 KTH 課程整理的三頁摘要，含原論文摘要與實驗設計、統計檢定的重點；想看全文要透過 IEEE
  - **前提知識**：知道 N-version programming 是什麼（摘要第一段有解釋）；和本章的關聯是「pseudo-oracle 的獨立性有多可靠」
- **On Testing Non-Testable Programs** — Elaine J. Weyuker，The Computer Journal 25(4):465–470（1982）；DOI [10.1093/comjnl/25.4.465](https://doi.org/10.1093/comjnl/25.4.465)
  - **核心貢獻**：指出「測試者總是能判斷輸出對不對」這個假設在很多程式上不成立，並討論沒有 oracle 時怎麼測
  - **讀哪裡**：需要出版社或圖書館權限（DOI 連結對自動化工具回 403，瀏覽器通常能開到摘要頁）；本章的引述經 Barr 等人 §5.1 與 Chen 等人的摘要轉引
  - **前提知識**：無
- **Verifying and Validating Software Requirements and Design Specifications** — Barry W. Boehm，IEEE Software 1(1):75–88（1984）；DOI [10.1109/MS.1984.233702](https://doi.org/10.1109/MS.1984.233702)
  - **核心貢獻**：「building the product right / the right product」這組區分的常見出處；整篇談怎麼在需求與設計階段就做 V&V
  - **讀哪裡**：需要 IEEE 權限；本章的定義經課程投影片轉引，有權限的讀者建議直接讀開頭的定義段落核對
  - **前提知識**：無

### 本 repo 的相關章節

- **[ai/spec_driven_development Ch 8 — 為什麼需求這麼難](../spec_driven_development/08-why-requirements-hard.md)**：validation 失敗的源頭常在需求文字本身；那一章拆解自然語言需求的八種缺陷，可以當成「規格為什麼會錯」的清單
- **[ai/ai_pm Ch 31 — 校準 AI 評審](../ai_pm/31-judge-calibration.md)**：把 LLM 評審當成 probabilistic oracle 來校準（TPR、TNR），是本章「誤放、誤報」在 LLM judge 上的實作；本課 Ch 31 會接著從 code 的角度做

規格有了、oracle 的種類也分清楚了，下一個問題是：agent 寫出來的 code 通常錯在哪裡？知道缺陷長什麼樣子，才知道該派哪一種 oracle 去抓它。

→ [Ch 3 Agent 產出的缺陷譜系](./03-agent-defect-taxonomy.md)
