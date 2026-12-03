# pm-case-study 變更紀錄

版本號放在 SKILL.md frontmatter 的 `metadata.version`（semver）：只改說明文字或修錯升 patch；加規則或改輸出格式升 minor；改了輸入或輸出的合約、下一站讀不了升 major。舊版完整保留在 `versions/<版本>/SKILL.md`，回滾時把它複製回 `SKILL.md`，並在這裡記一筆。

## 1.0.0（2026-12-03，Ch 34–35 定版）

0.1.0 是 Ch 21 依課程規格先寫的草稿，當時作者的參考案例還沒做。1.0.0 依 Part 8 實際做出來的 [case-study.md](../../artifacts/case-study.md)、[evidence-index.md](../../artifacts/evidence-index.md)、[demo-script.md](../../artifacts/demo-script.md)、[30-day-plan.md](../../artifacts/30-day-plan.md) 改寫。description 沒有改（這個 skill 沒有做過觸發測試，見下面「怎麼驗」）。

**改了什麼**

1. **證據索引的格式改成腳本讀得懂的**：0.1.0 的「位置（檔案與段落或行號）」改成《段落標題》與 `逐字片段` 兩種錨點；產物是一個反引號路徑；種類四選一。理由：行號會隨檔案修改漂移，段落標題與逐字片段可以被 `trace.py evidence` 檢查（標題存在、片段在那一節）。宣稱的寫法定為〔Cn〕。
2. **檢查從「一次性腳本或 ls 逐條核對」改成 `trace.py evidence`**（Ch 34 新增的子命令，實作在 `scripts/trace_evidence.py`），並要求在 `/tmp` 副本上用六種故意改錯確認它真的會擋（作者的對照組都 exit 1）。
3. **新增「開始之前」**：評測站要先有結論；上游的 `trace.py cite`、`chain`、`metrics` 先跑並凍結（作者的 `runs/ch34_upstream`），之後的證據可以指到它。
4. **案例六段各加寫法**，來自逐條審查實際抓到的問題（`runs/ch34_claim_check/result.md` 的 6 條部分支持）：同票的主題不要用「前三大」包裝挑選（C1）；評分標準自己的限定要一起寫（C7）；規則和後端改動是兩件事不要寫成一件（C13）；樣本數的前提是假設時要寫出來（C33）；「只有讀才看得到」說過頭（C36）；建立在假設上的倍數要限定在本案（C38）。另加「誠實清單」與「撤回的宣稱保留編號」。
5. **逐條審查寫成一個有步驟的節**：r0 存成 `.txt` 凍結、prompt 列全部檔名、**工作目錄的路徑要和 prompt 一模一樣、送出前逐一確認**（作者第一次攤平了路徑，40 條只判 5 條，`runs/ch34_claim_check_attempt1`）、很長的檔要提醒分段讀、收到結果先抽查引文、改宣稱與追加證據列、最後才凍結 `trace.py evidence`。
6. **展示稿**：加「先寫聽眾要做什麼決定」、時間取捨、現場不呼叫模型的理由、展示前一天的檢查、索引以外的追問怎麼答。模擬評審追問改成**選用**，並寫明作者這一輪沒有跑。
7. **30 天計畫**：從一句話擴成一週一站的範本（第 0 天、四週、PoC no-go 時後兩週改評非 AI 做法）。
8. 刪掉 metadata 的 `status: 草稿`。

**沒有改的**：「修的是宣稱，不是證據」與六段的骨架，0.1.0 就寫對了，作者實際做的時候照它走。

**怎麼驗**：**1.0.0 沒有實跑過。** Part 8 的參考產物是作者直接用配方 P 與腳本做的（逐條審查是 `runs/ch34_claim_check`），沒有透過這個 skill。這個 skill 也**沒有觸發測試**：Ch 21 的觸發測試只涵蓋 pm-feedback-synthesis、pm-prd、pm-eval（`runs/ch21_trigger/`）。Final Project 用它寫排會功能的案例時，要補三句該觸發、兩句不該觸發的測試，並照 [skill-review-checklist.md](../../artifacts/skill-review-checklist.md) 數人工修改點。

> **2026-12-03 補記**：Final Project 的 ST-12 叫用了它（[final/run-log.md](../../artifacts/final/run-log.md) F17，`runs/final/case_study`），人工修改點記在 [final/review.md](../../artifacts/final/review.md) 第 7 節；**上面說的觸發測試這一輪沒有補**，觸發與否仍沒有測過。

## 0.1.0（2026-12-03，Ch 21）

第一版：依課程規格寫成，作者的參考案例還沒做。原文保留在 `versions/0.1.0/SKILL.md`。
