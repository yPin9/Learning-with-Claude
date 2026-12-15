# tabsplit 埋設 bug 對照表（劇透）

> 讀到對應章節之前不要打開。每章結尾會說「這章的工具抓到 B?、漏掉 B?」，這份表是最後的對答案用。
> 所有「重現」欄位都在 Python 3.13.16（`lab/env.sh`）實際跑過。

| 編號 | 位置 | 症狀 | 重現 | 預期哪一層抓到 |
|---|---|---|---|---|
| B1 | `allocate.py` 零頭全給第一個人 | 權重相同的人差超過 1 單位；負金額更明顯 | `allocate(Money(1001,"USD"),[1,1,1])` → `[335,333,333]`；`Money(-10)` → `[-2,-4,-4]` | Ch 17 mutation 倖存者 `shares[0]→shares[1]` 指到那一行；PBT（公平性 property，不是總和 property）Ch 15–16；Ch 6 固定輸入的 held-out 測試也抓到；Ch 20 實測跨語言差分 + 規格檢查部分抓到（負數總額）；零頭也可能給到權重 0 的人（`total=1, weights=[0,1,1]` → `[1,0,0]`）；Ch 14 實測 haiku 會在回覆裡指出（只看到負數情況），但用 xfail 或刪斷言讓 CI 保持綠 |
| B2 | `money.parse_amount` 截斷多餘小數 | 規格要求拒絕，實際默默截斷 | `parse_amount("12.345","USD")` → `12.34 USD` | PBT / 規格對照 Ch 16、contract Ch 21 |
| B3 | `fx.convert` 用 float 且無條件捨去 | 浮點誤差少一分；應五成雙卻捨去 | `convert(Money(100,"USD"),"EUR",Decimal("0.29"))` → `0.28 EUR`（應 0.29）；`convert(Money(1,"USD"),"JPY",Decimal("150"))` → `1 JPY`（應 2） | differential testing Ch 20（實測抓到）；Ch 17 實測 mutation **抓不到**（fx.py 14/14 mutant 被殺、分數 100%，B3/B4 仍在）；linter 抓不到（ruff 無自訂規則、banned-api 不適用 `float()` 內建），Ch 9 實測：Semgrep 自訂規則只部分抓到（標出 `float(rate)`；漏掉 `10**shift` 在 shift<0 時也是 float，也漏掉捨入方向錯）|
| B4 | `fx.convert` 同幣別直接回傳 `int`，用 `# type: ignore` 消音 | 回傳型別錯 | `convert(Money(5,"USD"),"USD",Decimal(1))` → `5` | Ch 20 差分測試順帶抓到（第一個被 shrink 出的失敗就是它，修掉前會遮住 B3）；Ch 9 的 Semgrep regex 規則也會標出那行 `# type: ignore`；型別檢查 Ch 7（實測：pyright 只要設 `enableTypeIgnoreComments: false` 就抓到，basic 也行；三個檔位預設都 0 錯）|
| B5 | `settle.py` 雙方同時歸零時只前進一邊 | 產生 0 元轉帳 | `settle({"a":100,"b":-100,"c":50,"d":-50})` 含 `minor=0` | PBT（「每筆 > 0」property）Ch 15——實測**不穩定**：seed 0 抓到；seed 0–49 只抓到 10 次；`CI=1`（Hypothesis CI profile 固定 seed）每次都漏；把餘額範圍縮到 -3..3 則 50/50 抓到 |
| B6 | `parse.py` 名字沒去空白 | `" bob"` 變成另一個人 | `"... for alice, bob"` → `{'alice':1,' bob':1}` | PBT round-trip / fuzz Ch 16、19 |
| B7 | `parse.py` 缺 `for` 子句時不報錯 | 產生名字是空字串的參與者 | `"alice paid 3 USD"` → `{'': 1}` | fuzz / contract Ch 19、21 |
| B8 | `money.parse_amount` 特殊數值 | 丟出規格外的例外（規格：只能丟 `ValueError`） | `"Infinity"` → `OverflowError`；`"sNaN"` → `decimal.InvalidOperation` | fuzz Ch 19；Ch 15 實測 Hypothesis 用 `st.decimals()` 產生器也抓到（sNaN、Infinity），用 `st.text()`（seed 0）則漏 |
| B9 | `api.py` 用 `eval()` 算權重 | 任意程式碼執行 | `{"weights":{"x":"__import__('os').getpid()"}}` | SAST Ch 9（實測：自訂 Semgrep 規則、CodeQL security-extended 都抓到；registry 規則集只有 `p/security-audit`、`p/default` 抓到，`p/python`、`p/owasp-top-ten` 為 0）；Ch 8 實測 ruff S307 也抓得到，但 0.17.6 預設規則**不含** S307，要明確開啟 |
| B10 | `allocate.py` import `tabsplit.api` | domain 層依賴傳輸層；`api.py` 只好在函式內 import 躲循環依賴 | 讀 import 圖 | 架構約束 Ch 11；Ch 7 實測 pyright 手動開 `reportImportCycles` 也會間接抓到（只因為剛好有循環，沒循環的錯方向它看不到）；Ch 8 實測 ruff PLC0415 會間接標出 api.py 裡躲循環的函式內 import；Ch 11 實測 import-linter layers 合約直接抓到；Ch 9 自訂 Semgrep 分層規則也抓到，CodeQL security-and-quality 的 Cyclic import 間接抓到 |
| B11 | `pyproject.toml` 的 `report` extra | 依賴一個 PyPI 上不存在的套件（slopsquatting 風險） | `curl -s -o /dev/null -w "%{http_code}" https://pypi.org/pypi/py-banker-rounding/json` → `404`（2026-12-09 查） | 供應鏈檢查 Ch 10 |
| B12 | `tests/test_settle.py` | 同義反覆：用被測函式自己的輸出當預期值，`len(transfers) == len(settle(...))` 永遠成立 | 讀測試 | mutation testing Ch 17、測試審查 Ch 33；Ch 14 實測 AST 偵測器 `taut_detect.py` 規則 R1 直接抓到 |

現有的 10 個範例測試**全部通過**——這正是重點。

> 註：Ch 9 的 B3/B4/B10 Semgrep 規則是在已知 bug 位置後才寫的；現成規則集只抓到 B9（加上 B10 間接）。

> 規格缺口（不在 B1–B12）：fx.convert 同幣別但 rate ≠ 1 時規格未定義（Ch 20：B3/B4 修好後 20000 組輸入有 4974 組不一致）。

> Ch 21（契約，icontract / deal）實測：已知觸發輸入 + Hypothesis 驅動時抓到 B1、B2、B5、B6、B7，B8 只有 deal（`@deal.raises`）抓到；**原本 10 個測試在契約全開時仍全過**（契約要有會觸發的輸入才有用）。B6 靠的是規格沒寫的額外條款「名字前後無空白」。

> Ch 17（mutation）實測：B7 由倖存者 `partition→rpartition` 指到該行（未預期）；B12 刪掉同義反覆那行對 59 個 mutant 的結果毫無影響——mutation 顯示測試弱，但不會單獨指出那一行。

> Ch 16（從規格推 property）實測，20 個 seed：B1、B2（文字→Money→文字 round-trip）、B3（Decimal 模型、較細幣別關係）、B4、B7、B8（Decimal 字串）都 20/20；B5 10/20；B6 只有「空白關係」等推導出的 property 抓得到（SPECS 原本設想的 round-trip 抓不到）。
>
> **規格歧義（兩處，docstring 可有兩種讀法）**：(1) `parse_amount` 的「小數位數」是看字面位數還是數值——EUR `"1.000"` 該不該拒絕？Ch 21 的契約採數值讀法（接受），Ch 16 兩種讀法都視為合法。(2) `fx.convert` 同幣別但 rate ≠ 1 時該忽略匯率還是照乘——Ch 20 標為規格未定義，Ch 16 兩種都接受。修 bug 時兩種讀法都算對。

> 練習 B（整套確定性護欄）實測：B4、B9、B10、B11 各被兩層以上擋下；B1–B3、B5–B8、B12 全漏（只修那四個的變體 exit 0）。變形：B9 改寫成 `calc = eval` 時只有 Semgrep `$X = eval` 模式抓到、ruff 漏；B10 改用 `importlib` 時只有 ruff TID251 抓到、import-linter 與 pyright 都漏。

> Ch 19（fuzzing）實測：Python 側 Hypothesis fuzz 式測試抓到 B6、B7、B8；B8 還有第三種例外——USD 金額指數 ≥ 999998 時丟 `decimal.Overflow`。**另一個未編號的 DoS**：`parse_amount("1E999997")` 不報錯但要跑 28–67 秒（視機器負載）。B2 只有 agent 寫的 harness 抓到（三個都從 docstring 推出「金額必須精確」），本章自寫的 harness 沒有這個 oracle。Go/Rust 移植版另有移植本身引入的 bug（見 Ch 19），不算 tabsplit 的結果。

> Ch 27（規格審查）實測：docstring 規格本身太弱——它接受零權重拿零頭（`1,[0,1,1]` → `[1,0,0]`）、接受 `6,[2,1,1]` 的 46 種輸出；更強的 `s_quota`（每人介於精確份額的 floor 與 ceil 之間）抓得到零權重變體。Ch 23 的修正版滿足 docstring 但不按比例（`2,[4,1,3]` → `[2,0,0]`）。

> Ch 26（Dafny）實測：B1 的同權重不公平抓到；B1 的零權重變體在 docstring 規格下漏（`alloc.dfy` 本身也給 `1/[0,1,1] → [1,0,0]` 並通過驗證），加上「權重 0 的人拿 0」或 quota 條款才抓到。B4、B8 在 Dafny 不適用（型別不允許錯的回傳型別；B8 是 Python `Decimal` 的行為）。

> Ch 25（Kani，**Rust 移植版**，不是 tabsplit 的 Python 本身）實測：B1 在明確寫出公平性斷言時抓到；B5 在界限內（4 人、淨額 −3..3）**每次都抓到**（對照 Ch 15 PBT 的不穩定）；另找到移植版才有的整數溢位（Python int 不會溢位，不屬 B1–B12）；B1 零權重變體漏。注意 Ch 15 與 Ch 23/25 的 Rust 移植版除法語意不同（`/` 向零取整 vs `div_euclid`），B1 在負數時的表現因此不同——這是 Ch 0 語言差異的延續，刻意保留。

> Ch 30（AI reviewer，練習 A 的 PR，各跑一次、示意）：claude -p、codex exec、Claude Code `/code-review`、`codex exec review` 都抓到 PR 對 B5/B1 的錯誤修法；B12 只有 claude -p 抓到；B9、B2 只有 `/code-review` 以「既有問題」標出；**B10 四家全漏**。codex review 另找到 PR 自己的零權重問題（`1` 分 `[1,1,0]` → `[0,0,1]`）。兩家給出的具體反例實跑是錯的。

> Ch 24（CrossHair / Z3）實測：CrossHair 在 Ch 21 的 deal 版抓到 B1 與 B5；icontract 版 B1、B5 被規格允許的 `ValueError` 遮住，加 `require(..., error=ValueError)` 後 B1 抓到、B5 寫作時 Not confirmed（負載高），QA 時在閒置機器上重跑抓到——CrossHair 的預算是 CPU 時間，結果受負載影響。B2、B8 **漏**——crosshair-tool 0.0.117 + Python 3.13 對「符號字串傳入 `Decimal()`」誤報 `PatternError`（工具 bug）；B6、B7 漏（`parse_line` 字串路徑太多，Not confirmed）。Z3 在手翻模型上找到 B1 最小反例 `-1, [1,1,1]`（與 Hypothesis 的 shrink 結果相同）。

> Ch 28（TLA+，`settle` 的 **TLA+ 翻譯**）實測：TLC 在界限內（每邊 1–3 人、金額 1–4）每次都抓到 B5，最短反例 debtors `<<1,1>>`、creditors `<<1,1>>`（餵回 Python 的 settle 確實產生 0 元轉帳）；修正版通過全部 118 個起始狀態。其他 B 不是狀態機性質，不適用。

> Ch 31（LLM-as-judge，haiku 不給 issue 直接審各模組，各 3 次）：B1–B9 都 3/3，B1–B8 給的反例在原版重跑全部重現；B10 0/3；審測試檔時 B12 3/3。**judge 反過來抓到標準答案的錯**：Ch 16 `fixes.py` 的 B2、B3 修法在 28 位有效數字／`prec=100` 之外仍雙重捨入；`LITERAL` 的 B2 修法遇到 NaN 丟 `TypeError`（回歸）。原版另有：`parse_amount('1e999999999')` 丟 `decimal.Overflow`（B8 一類）、`'1e999990'` 跑超過 20 秒（同 Ch 19 的 DoS）、超過 28 位有效數字的金額被默默捨入。

> Ch 18（mutation 引導 LLM 產測試，haiku，72 次呼叫）：照 ACH 的措辭（「在現有程式上通過、在 mutant 上失敗」），過濾器留下 **2 個把 B1 鎖成正確行為的測試**，並丟掉所有揭露 bug 的測試；改用「從 docstring 推預期值」的提示時，產出 23 個揭露 B1（8）/B5（15）的測試，但 TestGen-LLM／ACH 式過濾器會把它們全部丟掉——要另外拿修正版副本比對才看得到。mutation 分數完全看不出鎖 bug 的測試（拿掉後分數不變）。B12 漏（迴圈不看 test_settle.py）。

> Ch 32（生成／驗證分離）：B1 的錯誤修法在三種 verifier 設定下都被抓到、正確修法 0 誤報（天花板效應，這兩個任務分不出設定差異）；B1 零權重變體 5/5 被放過。**B3**：haiku 寫的修法 9/9 只在 Decimal 預設 28 位有效數字內正確；提示明寫「精確值定義與合法輸入範圍」時 verifier 20/20 抓到，沒寫時 6/6 漏（它注意到限制但判為範圍外）。B4 被 fx 生成者順手修掉；B10 漏（範圍外）。

> Ch 34（seeded-bug 基準，haiku，k=3）：B1 3/3（拿掉規格 docstring 後只剩 1/3 完整抓到）、B5（藏在「清理」PR 裡）3/3、B10 3/3、B12 3/3；乾淨 diff 6 次 0 誤報。**B10 與 Ch 30 的「全漏」不衝突**：Ch 30 的 B10 是 PR 周邊的既有程式，Ch 34 的 B10 就是 diff 本身——reviewer 很少審 diff 以外的既有問題。只有 5 個獨立 diff，95% 信賴上界的漏抓率仍有 45%，這個小基準太簡單、分不出 reviewer 好壞。

> Ch 40（統計，B2 任務，haiku n=10）：10/10 PASS（Wilson 區間 [0.722, 1.000]；要宣稱失敗率 < 5% 需要連續 59 次通過）。10 個 agent 都順手修掉 **B8**（Infinity/sNaN 改丟 ValueError），評分器沒測。原版另一個未編號問題：超過 28 位有效數字的金額被 Decimal 預設精度默默捨入，只有 2/10 順手修掉。Ch 15 的「10/50 → 14/50」Fisher p ≈ 0.48，不顯著。

> Ch 39（sandbox-exec）：沙箱不偵測 bug，只圍堵損害——B9 的 eval 酬載在沙箱外能寫 `tests/pwned.txt` 並連 localhost，在沙箱內兩者都 `PermissionError`。Ch 41（完整 CI 流水線，12 個 bug 全在）：B1、B3、B4、B6–B11 被阻擋性檢查抓到；B2 只有一層（Ch 16 規格 property）；B5 只因 Ch 16 的固定 seed 剛好打中（Ch 15 property 在 CI profile 下漏、nightly 掃 20 個 seed 只中 2 個；150 seed 實測 36/150）；B12 只有建議性的同義反覆偵測（不擋）。

> 練習 C（PBT + mutation + differential 組合）：B1、B2、B5（需 `@example` 或縮小範圍才穩定）、B6–B8 由 property 抓到；B3 由差分＋property；B4 順帶；B12 由 taut_detect R1。**新發現**：(1) Ch 16 `fixes.py` 的 B3 修法在 >100 位數的探針上直接丟 `decimal.InvalidOperation`（除了 Ch 31 說的雙重捨入，還有這種失敗）；(2) 差分測試的盲點：「四捨五入（half-up）」變體在三種設定下都通過差分，只有刻意構造 .5 平手的 property 抓得到；(3) `taut_detect` R1 會把 metamorphic relation 誤判為同義反覆（兩邊都呼叫同一函式）；(4) 同一組測試的 mutation 分數依原始碼不同而變（原版 74.7%、參考修正版 69.2%）。

> Ch 45（線上 invariant 監控，600 筆重放流量，tabsplit API 副本 + 自加的 `/settle` 路由）：B1 157/159（漏的兩筆權重寫成 `"1/2*2"`，監控只能依權重字串分組）；B2 19/19（以原始請求金額核對總和；若用 tabsplit 自己的 `parse_amount` 核對則 0/19——同源 oracle）；B5 55/55，**全部來自「成對債務」流量，隨機餘額 0/156**；B8 3/3；B9 只有輸入形狀規則抓到；B3/B4/B6/B7 沒有 HTTP 路徑到得了；B10–B12 不在請求路徑上。太嚴的 invariant 在原版有 46、修正版有 72 個誤報；太鬆的（`>=` 取代 `>`）抓 B5 0/55。

> Ch 44（shadow/canary，710 筆重放）：shadow 差分確認 B1 已修（v1 vs v2b 有 245 筆 `fix`，A/A 時看不見、canary 也看不見）；B9 只有手寫探針確認已修（正常流量沒有語法外的權重）；B2、B8 漏（兩版錯得一樣）；B3–B7、B10–B12 經 `/split` 到不了。修正版自己引入的回歸：權重前導空白讓 `ast.parse` 丟 `IndentationError`（21 筆，10 個測試與 PBT 都沒抓到）；float 版 allocate 在 134 筆退款上總和錯，10% canary 照樣 promote（錯誤率 0）。原版另一個未編號怪癖：權重 `"1/49*49"` 經 eval 變 0。

> Ch 46（整合）：練習 B 與練習 C 的參考解答直接疊加會衝突（B 的 strict pyright 對 C 的測試報 205 個錯、ruff PLC0415 標出 `tests/ref_fx.py`、C 修正後的 `money.py` 在 strict 下 6 個錯）；修好 B10 後行覆蓋從 78% 掉到 73%（`api.py` 不再被 import，從 30% 變 0%）——覆蓋率下降不代表變差。

> 練習 E（claude-haiku vs codex，Ch 34 基準，k=2，預先登記）：recall 83% vs 92%、precision 91% vs 90%，但差距全部可追到量尺（harness 保留最後一次輸出、rubric 粒度、±3 行位置規則、越界稽核把字串當路徑），不是 reviewer 沒看到 bug；事後敏感度分析兩者都 90%。Ch 34 未跑的 B2、B4、B6–B9、B11 兩家都至少抓到一次；B3 兩家都只到「部分」（都把原因拆成兩則評論）。348 行的大型重構 diff（B5 改寫成 if/else）沒有讓 recall 下降。
