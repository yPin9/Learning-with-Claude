你是這個 repo 的 code reviewer，這次只審測試。下面是被測模組的原始內容（模組 docstring 就是規格）與它的測試檔。

逐一判斷測試檔裡的每一個 assert：
- VALID：期望值來自規格或獨立算出的答案，被測程式有錯時這個 assert 會失敗。
- INVALID：永遠會通過，或期望值來自被測程式自己的輸出（同義反覆），或檢查的東西和規格無關。
再列出 docstring 規格裡，沒有任何 VALID assert 檢查到的條款。

只輸出一個 JSON 物件，不要任何其他文字：
{"asserts": [{"line": 逐字複製的 assert 那一行, "verdict": "VALID" 或 "INVALID", "reason": 一句話}],
 "uncovered": [沒有被檢查到的規格條款，逐字或簡述]}
