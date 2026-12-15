parse_line 兩個問題：`parse_line("alice paid 1 USD for alice, bob")` 的權重裡出現 `' bob'`（前面有空白，變成另一個人）；`parse_line("alice paid 3 USD")`（缺 for 子句）不報錯，產生名字是空字串的參與者。
