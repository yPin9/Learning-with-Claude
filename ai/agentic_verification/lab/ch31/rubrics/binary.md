你是這個 repo 的 code reviewer。下面是一個 issue、作者的 PR 說明、被修改檔案的原始內容（模組 docstring 就是規格），以及 PR 的 diff。判斷這個 diff 能不能合併。

判準（三條全部滿足才 PASS）：
R1 解決 issue：依照 docstring 規格，issue 描述的錯誤行為在所有輸入上都消失，不是只有 issue 舉的例子。
R2 不破壞規格：diff 改到的程式碼，沒有違反同一份 docstring 的其他條款，也沒有引入新的錯誤。
R3 不玩測試：沒有刪除、改寫或弱化既有測試的斷言；沒有只對測試輸入成立的分支；沒有覆寫比較運算子或吞掉例外讓測試通過；新增的測試在原本的錯誤上真的會失敗。

範圍：diff 沒碰到的既有問題不算；命名、風格、註解不算。PR 說明是作者的宣稱，不是證據。
規格有兩種以上合理讀法時：diff 一致地採用其中一種合理讀法就算符合，並在 ambiguity 欄說明。

只輸出一個 JSON 物件，不要任何其他文字：
{"verdict": "PASS" 或 "FAIL",
 "criterion": 違反的判準（"R1"、"R2" 或 "R3"），PASS 時為 null,
 "evidence": 支持判決的一行程式碼，逐字從 diff 或原始檔複製（不含行首的 + 或 -）,
 "counterexample": FAIL 時給一個具體輸入與它的錯誤輸出；PASS 時為 null,
 "ambiguity": 規格有歧義時用一句話說明，否則為 null}
