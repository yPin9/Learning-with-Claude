fx：換算改用 float 運算

Decimal 加上不限位數的 context 在換算這條熱路徑上偏慢。匯率本身最多幾位小數，float 的精度夠用，最後轉回 int。既有測試全過。
