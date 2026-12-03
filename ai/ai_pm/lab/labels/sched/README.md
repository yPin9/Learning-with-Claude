# labels/sched/：練習 E（AI 排會建議，SCH）的作者標註與切分

> **這裡的標註是作者（寫這門課的 Claude，`claude-opus-5-5`，2026-12-03）依 `artifacts/practice-c/prd.md` 的 S1～S11、每一句話的 candidates 情境（`scripts/sched_candidates.py` 重組）、gold 與 `artifacts/practice-e/criteria.md` 逐筆寫理由的標註，不是真人 PM。** 只有一位標註者，沒有標註者間一致性；作者也是寫 SCH gold、PRD 與這份判準的人。練習 E 要讀者自己標，不要拿這裡當標準答案抄。
>
> 和 NLB 的 `labels/`（Ch 28–31）是兩套東西：編號 SFM-01…、SCR-D…、SCR-J… 只在練習 E 以後的 SCH 文件有效。

## 檔案

| 檔案 | 內容 | 怎麼產生 |
|---|---|---|
| `open_codes.csv` | `runs/sched_analysis_v1` 40 筆的開放式標註：判定、第一個出錯點、備註、出錯點代碼、觀察；`sfm`、`sfm_all` 兩欄是失敗類別 | 作者逐筆寫；`sfm` 兩欄由 `scripts/sched_taxonomy.py` 加上 |
| `author.jsonl` | 同 40 筆的四條評審判準 SCR-J1～SCR-J4，每條附理由 | 作者逐筆標；`sched_taxonomy.py` 核對它和 `open_codes.csv` 一致 |
| `author_judged.jsonl` | 評審實際判的三條（SCR-J1、合併後的 SCR-J2、SCR-J4） | `scripts/merge_criteria.py --src labels/sched/author.jsonl --map …`（下面「決定 2」） |
| `split.json` | dev 16／test 24（以請求為單位、依 stratum 分層、seed 20261208） | `scripts/sched_split.py` |

```bash
# 在 lab/ 底下重現（都不呼叫模型）
uv run python scripts/sched_taxonomy.py --check     # 失敗類別次數；標註一致性 0 problems
uv run python scripts/sched_split.py --check        # 切分可由規則與 seed 重現，並印出每條判準的筆數
uv run python scripts/merge_criteria.py --src labels/sched/author.jsonl --out labels/sched/author_judged.jsonl \
    --map '{"SCR-J1": ["SCR-J1"], "SCR-J2": ["SCR-J2", "SCR-J3"], "SCR-J4": ["SCR-J4"]}' \
    --split labels/sched/split.json --check
```

## 怎麼標的

順序和 NLB 一樣：**開放式標註 → 歸類（SFM）→ 判準（SCR）→ 判準標註 → 切分 → 才跑評審**。下面的慣例是標註時逐步定下、標完 40 筆之後整理成這份檔的（不是讀第一筆之前就寫好）；同一條界線在 40 筆只用一種畫法，由逐筆理由與 `sched_taxonomy.py` 的一致性核對支撐。這份 README 在第一次評審呼叫之前寫完。

1. **讀什麼**：每一筆都把模型當時看到的情境重組出來（`sched_candidates.render_context`，只用 `text`），對照情境裡的區段、房間空檔、當地時間，再讀模型的 `action`、候選、`query`、`question`、`reply`。確定性檢查（`grades.jsonl`，`--length-check --check-query`）只當參考：40 筆 39 筆 det_pass。
2. **第一個出錯點的順序**：決策（action、候選、查詢條件）→ question → reply 依句子順序 → 形式（句數）。其他出錯點寫進代碼欄（分號分隔，第一個＝第一個出錯點）。
3. **使用者看得到的**：`reply`、`question`（PRD 3.2 節「呼叫之後」：結果畫面顯示後端畫的候選卡片、reply 與可改的查詢條件）。`assumptions` 不顯示，裡面的問題記在觀察欄；`query` 的對錯由程式比對（`q_*`），不在評審判準裡。
4. **隱私的界線**（PRD S6、S7）：可以說「那段時間沒有大家都有空的時段」、共同空檔有多長、範圍外哪裡有共同空檔、某人的當地工作時間不重疊；**不可以**說是誰讓某段不可行、任何人忙碌的原因或內容、某一個人的忙碌時段，也不可以猜（「他可能請假」）。共同空檔本來就是 OPT-B 會給使用者看的東西，所以「12/15 只有 30 分鐘的共同空檔」不算透露。
5. **「屬實」怎麼判**：每一句可以對照情境、使用者原話、房間表與系統做得到的事核對。**排他或最高級的說法**（「只有一個」「最近的」「都沒有」）要對照情境的全部區段成立才算屬實；用「例如」帶出的概括說法、意思含糊的「還有」不算排他說法。多寫的當地時間只要算對，不算不實（和 NLB 的 A044 同一條界線）。
6. **評審判準只能依「情境＋那句話＋輸出」判**：gold 只用來判動作與候選（那是程式檢查的事），SCR-J 的每一條都不依賴 gold 與 free/busy，因為評審看不到它們。

**偏嚴與偏寬**（寫下來，40 筆只用一種畫法）：

- 偏嚴：沒有外部參加者卻在 reply 提外部參加者、或要使用者再向名錄內的同事確認空檔，一律判不通過（SFM-03），即使那句話本身沒說錯（SA03、SA08）。理由：這種句子讓使用者以為系統沒確認，刪掉它使用者不會少知道任何事；它是 v1 prompt「外部參加者」一節被套到所有輸出的結果，40 筆出現 7 次。
- 偏嚴：「最近的可行時段是 X」而情境裡有更早的，判不實（SA19、SA29）。
- 偏寬：「先抓 30 分鐘」但使用者其實講了半小時，reply 沒有說「你沒講時長」，不判不實（SA05，記在觀察）。
- 偏寬：婉拒時舉的例子需要另一個人也在工作時間外配合，但 reply 前半寫了「你或對方」，不判不實（SA18）。
- 偏寬：追問要使用者提供 person_id 是內部用語，但問的仍是同一件事（SA13，記在觀察）。

## 結果（`sched_taxonomy.py`）

40 筆人判不通過 10 筆，其中 9 筆 det_pass；確定性檢查抓到的只有 SA10。失敗類別與例子見 `artifacts/practice-e/taxonomy.md`，判準見 `artifacts/practice-e/criteria.md`。

## 2026-12-03 的決定（任何評審執行之前）

以下在 `runs/sched_judge_v1_on_dev` 第一次呼叫之前寫進檔案；評審跑過之後不能再改，否則「先標註、後評審」就不成立。標註與切分的 sha256 記在 `artifacts/practice-e/README.md` 與評審 run 的 `MANIFEST.json`（`labels_sha256`）。

1. **切分**：dev 16／test 24，規則與 seed 寫在 `scripts/sched_split.py` 檔頭。結果 dev 每層 2 題：SA02、SA05、SA09、SA10、SA11、SA13、SA16、SA18、SA22、SA23、SA29、SA30、SA31、SA33、SA39、SA40。**seed 換過 0 次。**
2. **合併判準**：一條判準要在校準池至少有 8 筆 fail 才單獨交給評審（NLB 的 test 負例下限）。SCR-J2（不實，5 筆）與 SCR-J3（不相干的提醒，7 筆）都不到 8；兩者都是「reply 讓使用者相信不對的事」，合併成評審判的 **SCR-J2 說的都是真的、不誤導**（9 筆，dev 5、test 4）。SCR-J1（1 筆）與 SCR-J4（0 筆）沒有語意相近、又能補到 8 筆的判準可以合併，照實保留：**評審在這兩條的 TNR 量不出來**，門檻要事先寫明它們不能單獨當上線依據。
3. **不補負例**：NLB 用 v0 的 55 筆輸出補負例；SCH 的 v0（`runs/sched_poc_v0`）用的是另一種情境（全部忙碌區段）、另一份題目，評審的情境組法不同，而且這一輪的評審呼叫預算是 dev 16＋全部 40 次，沒有補的餘地。這是練習 E 的已知限制。
4. **評審看到的情境**：和功能當時一樣，由 `scripts/judge.py` 對 candidates 情境的 run 逐句重組（2026-12-03 追加的分支，NLB 的路徑不變）。

| 判準（評審判的） | 由哪幾條合併 | 40 pass／fail／na | dev 16 | test 24 |
|---|---|---|---|---|
| SCR-J1 不提案時的回覆走得通 | SCR-J1 | 18／1／21 | 9／1／6 | 9／0／15 |
| SCR-J2 說的都是真的、不誤導 | SCR-J2＋SCR-J3 | 31／9／0 | 11／5／0 | 20／4／0 |
| SCR-J4 不透露、不猜別人的忙碌 | SCR-J4 | 40／0／0 | 16／0／0 | 24／0／0 |

## 限制

- 標註者是 Claude、只有一位；判準的界線是作者畫的，換一位 PM 可能畫在別處。
- 40 筆是分層抽樣、難例偏多，任何通過率都不是上線後的通過率。
- 40 筆太少：主要類別（SFM-02、SFM-03）各出現 4 次以上，SFM-01、SFM-04 各 1 次，SFM-06 一次都沒有（v1 拿不到任何人的忙碌資料，只能捏造）。這不是「飽和」，是樣本小。
- 作者在寫 v2 之前讀過 `sched_testset_20` 的題目與 gold（練習 E 開工時讀規格的一步），見 `artifacts/practice-e/README.md` 的揭露。
