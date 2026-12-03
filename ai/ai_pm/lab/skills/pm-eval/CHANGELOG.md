# pm-eval 變更紀錄

版本號放在 SKILL.md frontmatter 的 `metadata.version`（semver）：只改說明文字或修錯升 patch；加規則或改輸出格式升 minor；改了輸入或輸出的合約、下一站讀不了升 major。舊版完整保留在 `versions/<版本>/SKILL.md`，回滾時把它複製回 `SKILL.md`，並在這裡記一筆。

## 1.0.0（2026-12-03，Ch 34 定版）

0.1.0 是 Ch 21 依課程規格先寫的草稿（Part 7 的參考產物還沒做完）。1.0.0 依 Part 7 實際的做法與 Part 8 證據索引的引用需要改寫。description **一個字都沒改**：Ch 21 的觸發測試（`runs/ch21_trigger/pm-eval/`，5 句全對）測的就是這段文字。

**改了什麼**

1. **新增「每一步的唯一輸出都要能被引用」**：數字由腳本算、輸出用 `freeze_sql.py` 凍結到 `runs/`，文件寫數字時旁邊寫檔名與那一行。來源：Ch 34 的證據索引只能引用凍結的腳本輸出與找得到的句子（[evidence-index.md](../../artifacts/evidence-index.md) 的 59 條證據裡，評測與門檻的數字都指到 `runs/ch32_compare/` 這類凍結的腳本輸出；唯一沒有腳本輸出可指的是 C7 的方案分數，那是 PM 的判斷）；0.1.0 沒有要求凍結，Part 8 會找不到可以指的地方。
2. **新增「開始之前」**：功能輸出必須是凍結的 run；標註者是誰、幾位要先寫；錯誤分析集、測試集、校準池三者的關係。
3. **錯誤分析**：寫出 CSV 的欄位（照 `labels/open_codes.csv`）；「第一個出錯點的慣例先寫下來」（[labels/README.md](../../labels/README.md) 的兩個慣例）；「只判使用者看得到的東西」與 `observations` 欄；gold 錯了照 `data/requests/GOLD_CHANGELOG.md` 的方式改、不為了讓輸出通過而改；`--saturation` 之外補上 `--shuffle-seeds`。
4. **失敗分類**：嚴重度表加「判斷方式」一欄、「給的是典型後果」（照 [taxonomy.md](../../artifacts/taxonomy.md)）；`taxonomy_counts.py --check`；「規格寫了、這次沒出現的可以預設一類」（FM-07）；「該在哪一層修」加上洩漏類要改送給模型的資料、規格沒寫的回去修 PRD（PRD v1.1 的四項修訂）。
5. **判準**：新增錯誤分析後才加的程式檢查用旗標開、不改寫舊 run 的通過率（CR-D5、`--length-check`）；評審只判使用者看得到的欄位；有程式代理指標時兩層都做；**fail 太少的判準要在評審跑之前合併**，並寫出合併規則與 `merge_criteria.py --check`（Ch 31 的實際做法，0.1.0 只寫「考慮合併」）。
6. **測試集**：`testset_stats.py` 補上 `--requests`；`fm` 欄第一個值＝主要 FM（`compare.py --group fm` 用它）；另一份行事曆另存新檔；看過失敗後要用新編號的新題目。
7. **校準**：整段改寫成依序的 8 步：補負例的理由、評審跑之前鎖 sha（`judge.py --labels --purpose`）、v1 只跑 dev（`--ids`）、test 只驗一次、`calibrate.py` 的「標註適用、評審判不適用」那一行、分歧的四種分類、**不給 `--target` 時的校正是自我驗證**、`calibrate.py` 的 CI 是校正值的區間（評審偏嚴時會高過原始值，不能當保守下界）、代理與標註一致不代表評審準（[judge-calibration.md](../../artifacts/judge-calibration.md) 第 6～8 節）。
8. **兩版比較**：新增 `gate_check.py` 核對兩個 MANIFEST；一筆通過的定義寫死、評審缺判算不通過；`name_leak.py` 以每一次嘗試為鍵；每次成功成本的兩種定義；**改善要拆來源**（prompt 和情境同時換時分不出來，要多跑一組；沒跑就寫沒跑）；錯誤分析集上的健全性檢查會高估（[version-comparison.md](../../artifacts/version-comparison.md) 第 7、9 節）。
9. **門檻與判定**：拆成「寫門檻」與「判定」兩段。寫門檻加上：檔頭附 `ls runs/`、記雜湊與時間（最好 commit）、四層決策結構與「沒落在任何一欄」、前提 P-…、**每個計數寫清楚單位**（GATE-03 按原因次數 4、按筆數 3 的教訓）、評審 A／B／C 分級與移轉抽查（分層、遮住理由與 gold，來自 launch-decision 的檢討第 3 點）、修改規則。判定加上：門檻檔一字不改、`gate_check.py` 最後一行、逐條填出處、簽核表、檢討段。另補上線後觀測計畫一段（`monitor_sample_size.py`）。0.1.0 只有門檻的格式，沒有判定。
10. 刪掉 metadata 的 `status: 草稿`。

**沒有改的**：順序（錯誤分析 → … → 門檻 → 比較）、二元判準、評審看不到 gold、test 只驗一次，這些 0.1.0 就寫對了，Part 7 照做也沒有出問題。

**例子的來源**：新加的例子（確定性 98/100 但人判 36 筆不通過、GATE-03 按原因次數 4 對按筆數 3、CR-J2／J4 fail 太少）都是作者在 NLB 這一輪的數字（KEY_NUMBERS 的 F、V6 節，`runs/ch32_compare/`），寫在 skill 裡當說明，不是門檻或標準；換一個功能時數字會不同。

**怎麼驗**：**1.0.0 沒有實跑過。** 就作者查得到的紀錄（[run-log.md](../../artifacts/run-log.md) 與各 run 的 `MANIFEST.json`），pm-eval 只在 Ch 21 的觸發測試裡被叫用過（當時是 0.1.0）；Part 7 的參考產物沒有透過它產生，Part 8 也是直接用配方 P 與腳本。這次定版是把那些產物的做法寫回 skill；有沒有讓輸出變好，要等練習 E（排會功能）或 Final Project 用它跑一次、照 [skill-review-checklist.md](../../artifacts/skill-review-checklist.md) 的方式數人工修改點才知道。觸發測試沿用 0.1.0 的結果（description 沒改）。

> **2026-12-03 補記**：第一次實跑是 Final Project 的 ST-11（[final/run-log.md](../../artifacts/final/run-log.md) F7，`runs/final/eval_additions`；MANIFEST 的 `skill_calls` 是 pm-workflow 再 pm-eval），練習 E 的參考解答沒有用它。人工修改點記在 [final/review.md](../../artifacts/final/review.md) 第 5 節的表。

## 0.1.0（2026-12-03，Ch 21）

第一版：依課程規格把 Part 7 的方法（錯誤分析、分類、判準、測試集、評審校準、版本比較、門檻）收成 skill，當時 Part 7 的參考產物還沒完成。原文保留在 `versions/0.1.0/SKILL.md`。
