"""stlab：小灶外送的資料工廠、估計式、模擬迴圈與文字圖表。

world  產生資料；每個產生器回傳 (df, truth)，truth 是封著的答案
est    估計式；每一支都在 tests/ 和 statsmodels、scipy 或解析解對過答案
sim    重複抽樣幾千次，量一個方法準不準
dag    因果圖：d 分離與後門準則
txt    直方圖、折線、森林圖、表格，全部印成文字
"""
