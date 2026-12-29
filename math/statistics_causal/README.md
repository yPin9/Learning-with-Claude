# 統計與因果推論學習筆記：這個改動真的有效嗎

> 給會寫程式、統計生疏，工作上要替「有沒有效」簽字的人。

這門課處理三個問題：你在估什麼、你有多確定、什麼情況下不能這樣說。每一條公式都推導到看得懂為什麼，再用模擬驗證。全課跟著一家虛構的外送平台走，資料由一座「知道真正答案」的工廠產生：先用方法估，再打開答案，看自己離多遠、是哪個假設害的。

## 為什麼學這個？

- **算對了，仍然可以錯得離譜**：Ch 1 的投影片有六萬筆樣本、極窄的區間、趨近於零的 p 值，結論卻讓公司倒賠。問題不在計算，在那個數字回答的是另一個問題。
- **多數改動沒辦法做完美的實驗**：全台同一天改價、只有一個區試辦、兩組搶同一批外送員。你會學到各種設計能救回什麼、要相信什麼，以及什麼時候該承認不知道。
- **從讀報告的人變成審報告的人**：練習 F 與 Final 訓練的是同一件事：在別人的分析送進董事會之前，找出會讓結論翻盤的那一個假設。

## 先修知識

- Python（程度：能讀懂 numpy 陣列運算與短腳本）
- 高中數學（程度：看得懂 Σ 與平方根；微積分只在進階段落出現，跳過不影響）
- 沒有也沒關係的：統計學、計量經濟學、R
- 建議先翻過：[ux_leadership Ch 19](../../product/ux_leadership/19-ab-testing.md)，那裡有一次完整的 A/B 判讀；本課接著講每一步為什麼，以及做不了 A/B 的時候怎麼辦

## 課程地圖

### Part 1 — 機率與抽樣（Ch 0–6）
- [Ch 0 環境搭建：一座知道答案的資料工廠](./00-environment-setup.md)
- [Ch 1 全貌：這個改動真的有效嗎，先問三個問題](./01-three-questions.md)
- [Ch 2 條件機率：警報響了，真的出事的機會多大](./02-conditional-probability.md)
- [Ch 3 期望值與變異數：後面每一條公式的積木](./03-expectation-variance.md)
- [Ch 4 分布與長尾：平均數什麼時候會騙人](./04-distributions-long-tail.md)
- [Ch 5 抽樣與標準誤：換一批人，數字會晃多少](./05-sampling-standard-error.md)
- [Ch 6 中央極限定理：為什麼常常成立，什麼時候失效](./06-central-limit-theorem.md)
- [練習 A：替長尾指標挑一個估計式](./practice-a-long-tail-estimator.md)

### Part 2 — 估計與檢定（Ch 7–12）
- [Ch 7 信賴區間：95% 說的是方法，不是這一次](./07-confidence-intervals.md)
- [Ch 8 自助法：沒有公式的時候，拿資料當母體](./08-bootstrap.md)
- [Ch 9 假設檢定與 p 值：它回答的不是你想問的那一題](./09-hypothesis-testing-p-values.md)
- [Ch 10 檢定力與最小可偵測效果：先算看不看得到，再決定做不做](./10-power-mde.md)
- [Ch 11 多重比較：看二十個指標，總有一個會贏](./11-multiple-comparisons.md)
- [Ch 12 比例與比率指標：分母也在晃](./12-proportions-ratio-metrics.md)
- [練習 B：實驗設計書：在跑之前就知道會怎麼判](./practice-b-experiment-design-doc.md)

### Part 3 — 實驗（Ch 13–19）
- [Ch 13 潛在結果與隨機分派：擲銅板為什麼能代替平行世界](./13-potential-outcomes-randomization.md)
- [Ch 14 變異縮減與 CUPED：用實驗前的資料換樣本數](./14-variance-reduction-cuped.md)
- [Ch 15 偷看與序貫檢定：想隨時看，就要付隨時看的價錢](./15-sequential-testing.md)
- [Ch 16 樣本比例不符：數字漂亮之前先看人數](./16-sample-ratio-mismatch.md)
- [Ch 17 網路效應與切換式實驗：兩組搶同一批外送員](./17-interference-switchback.md)
- [Ch 18 異質效果：對誰有效，以及怎麼不騙自己](./18-heterogeneous-effects.md)
- [Ch 19 長期效果與代理指標：兩週的實驗，半年的決定](./19-long-term-surrogates.md)
- [練習 C：實驗分析器：十份報告，幾份可以簽字](./practice-c-experiment-analyzer.md)

### Part 4 — 迴歸與建模（Ch 20–27）
- [Ch 20 線性迴歸：「其他條件相同」到底做了什麼](./20-linear-regression.md)
- [Ch 21 共線與遺漏變數：係數為什麼會換邊](./21-collinearity-omitted-variables.md)
- [Ch 22 邏輯迴歸：勝算比不是倍數](./22-logistic-regression.md)
- [Ch 23 分群與聚類標準誤：兩千四百列不等於兩千四百份資訊](./23-clustered-standard-errors.md)
- [Ch 24 時間序列基礎：趨勢、季節與自相關](./24-time-series-basics.md)
- [Ch 25 存活分析：還沒退訂的人也是資料](./25-survival-analysis.md)
- [Ch 26 貝氏估計：把事前的判斷寫成數字](./26-bayesian-estimation.md)
- [Ch 27 層級模型與收縮：三單遲到兩單的店是不是最差](./27-hierarchical-models.md)
- [練習 D：退訂預測與店家排名：兩份會得罪人的報表](./practice-d-churn-and-ranking.md)

### Part 5 — 沒有實驗的因果（Ch 28–37）
- [Ch 28 因果圖與後門準則：該控制什麼，先畫再算](./28-causal-graphs-backdoor.md)
- [Ch 29 碰撞點與壞控制：多控制一個變數，答案反而錯](./29-colliders-bad-controls.md)
- [Ch 30 配對與傾向分數：替每個持卡人找一個替身](./30-matching-propensity-scores.md)
- [Ch 31 差異中的差異：平行趨勢要靠什麼相信](./31-difference-in-differences.md)
- [Ch 32 分批採用：早上線的區不能當晚上線的對照](./32-staggered-adoption.md)
- [Ch 33 斷點迴歸：299 點和 300 點的人](./33-regression-discontinuity.md)
- [Ch 34 工具變數：隨機的是邀請，不是辦卡](./34-instrumental-variables.md)
- [Ch 35 合成控制：只有一個試辦區的時候](./35-synthetic-control.md)
- [Ch 36 中斷時間序列：全台同一天改價](./36-interrupted-time-series.md)
- [Ch 37 敏感度分析：看不見的變數要多強才能翻案](./37-sensitivity-analysis.md)
- [練習 E：免運卡值不值得：一個問題，五種設計](./practice-e-one-question-five-designs.md)

### Part 6 — 從分析到決定（Ch 38–41）
- [Ch 38 實驗平台：讓正確的做法變成預設值](./38-experimentation-platform.md)
- [Ch 39 可重現分析：半年後有人問這個數字怎麼來的](./39-reproducible-analysis.md)
- [Ch 40 把不確定性講給決策者聽](./40-communicating-uncertainty.md)
- [Ch 41 因果宣稱的審查清單](./41-causal-claims-checklist.md)
- [練習 F：審稿：三份準備送董事會的因果報告](./practice-f-review-three-reports.md)
- [Final Project：準時保證：從一句宣稱到一份可以簽字的決策包](./final-project-causal-decision-package.md)

## 學習方式建議

1. **先估，寫下來，再打開答案**：`stlab/world.py` 是答案卷，做完那一章再讀。看過答案的分析，不算練習。
2. **故意破壞假設**：多數產生器有一個開關會讓方法失效，例如 `manipulation=True`、`parallel=False`。看它錯在哪個方向，比看它成功有用。
3. **時間有限就走這條線**：Ch 1、5、7、9、10、13、20、28、29、37、41。

## 資料與限制

合成資料只能證明「這個方法在這種機制下會怎樣」，不能證明真實世界長成這樣。引用外部研究的地方附有出處與條件。

## 精選資料庫

- **[Causal Inference: What If](https://miguelhernan.org/whatifbook)** — Miguel Hernán、James Robins：流行病學傳統的標準教科書，作者網站提供全文；Part 5 的最終依據
- **[The Effect](https://theeffectbook.net/)** — Nick Huntington-Klein：幾乎不用數學，把識別講得最清楚；Part 5 的第二本書
- **[Causal Inference: The Mixtape／The Remix](https://mixtape.scunning.com/)** — Scott Cunningham：DiD、斷點、合成控制的歷史與程式
- **[Causal Inference for the Brave and True](https://matheusfacure.github.io/python-causality-handbook/landing-page.html)** — Matheus Facure：Python 實作，產品情境多
- **[Trustworthy Online Controlled Experiments](https://www.cambridge.org/core/books/trustworthy-online-controlled-experiments/D97B26382EB0EB2DC2019A7A7B518F59)** — Ron Kohavi、Diane Tang、Ya Xu：Part 2、3 與 Ch 38 的背景讀物
- **[Forecasting: Principles and Practice](https://otexts.com/fpp3/)** — Rob Hyndman、George Athanasopoulos：Ch 24 之後想做預測的下一步
