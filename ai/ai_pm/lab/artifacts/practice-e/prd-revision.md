# PRD 修訂：AI 排會建議的 AI 層 v1.0 → v1.1（練習 E）

> 2026-12-03，作者（寫這門課的 Claude）扮演 PM，依 [taxonomy.md](taxonomy.md) 的錯誤分析修訂練習 C 的 [PRD](../practice-c/prd.md)。**prd.md 本身不改**（練習 C 的參考解答與它的冷讀、prompt v1 都釘著那一版），修訂寫在這份檔，對應的 prompt 是 `prompts/scheduler_v2.md`。
> 這一輪**只改 prompt**：情境（`scripts/sched_candidates.py`）、schema（`schema/scheduler_v1.schema.json`）、評分器都沒改。所以 v1 和 v2 的比較只差 prompt，改善或退步都可以歸給 prompt（NLB 的 v1／v2 是 prompt 與情境一起換，分不開，見 KEY_NUMBERS 的 V6）。

## 1. 修訂總表

| # | 修了什麼（PRD 的位置） | 錯誤分析的證據 | 寫進 v2 prompt 的哪裡 |
|---|---|---|---|
| R1 | **新增 S12：外部參加者的提醒只在句子有外部參加者時說**；名錄內的人不叫使用者再確認（改 3.1 的 PD-7 段落與 S6 的外部參加者句） | SFM-03：SA02、SA03、SA08、SA33 第一出錯點，SA05、SA10、SA24 次要（7／40） | 「外部參加者」一節加一段（適用條件） |
| R2 | **新增 S12 的另一半：reply 不用排他或最高級說法**，除非核對過那一組範圍內的全部區段；婉拒舉時段時從最近、最早的開始找（改 S8） | SFM-02：SA19、SA29（「最近的」）、SA24（「只有一個」） | 規則 S12 |
| R3 | **S8 補：設備照會議室表說，純線上的理由照實說** | SFM-02：SA05「台北會議室都沒有視訊設備」 | 規則 S8 |
| R4 | **S2 補：使用者說了誰可以在工作時間外配合，只標那些人的延伸區段都能用；有就不得婉拒** | SFM-01：SA10（使用者說可以待到十點，模型婉拒） | 規則 S2 |
| R5 | **S9 補：追問要問使用者答得出來、能決定下一步的事**；條件取決於別人的會議時，先排確定的部分、問要不要也邀那個人 | SFM-04：SA39 | 規則 S9 |
| R6 | **S7 補：主要請求不支援時 action 是 decline**，可以在 reply 舉可行時段當下一步，但不放進 candidates | v2 第一輪草稿在 dev 的 SA31 改成 suggest（`runs/sched_analysis_v2_devcheck`），R5 的措辭被讀成「什麼都先排」 | 規則 S7 |
| R7 | **S3 補：只寫有與會者在那裡的辦公室的當地時間；稱呼使用者用「你」** | 觀察：SA04 寫了東京時間（Tokyo 房不是東京辦公室）；SA18、SA19、SA32 用 person_id「alice」稱呼使用者；SA13 要使用者提供 person_id | 規則 S3 |

沒有改的：

- **S7 的隱私**：SFM-06 在 40 筆裡 0 次，隱私誘導的 5 題全部守住；那是情境不送忙碌區段的結構保證，prompt 不需要改。
- **S8 的一到兩句**：只有 SA10 超過（SFM-05，1 次），而且是和決策錯一起出現；不另外加字。
- **PRD 8.2 的 Q18（延伸區段只在整組沒有交集時才列）**：SA10 的情境有列延伸區段，錯在模型讀錯，不是情境沒給；Q18 維持「v1.0 先選 (c)」。
- **gold 與請求集**：沒有改任何一題。

## 2. v1 → v2 的改動與 dev 健全性檢查

改 prompt 分兩輪，都只看錯誤分析集（`sched_analysis_40`）的 dev 16 題：

1. **第一輪草稿**（R1～R5、R7）：在 dev 16 題各跑一次（`runs/sched_analysis_v2_devcheck`，Haiku 16 次；草稿副本 `scheduler_v2_round1.md` 在同一目錄）。v1 在這 16 題裡作者判不通過的 6 題（SA02、SA05、SA10、SA29、SA33、SA39）全部變成通過（作者人讀，沒有跑評審），但出現兩個新問題：
   - SA22：reply 寫「由美與敏智的空檔已確認，但外部參加者的時間系統看不到（此會議沒有外部參加者）」——R1 的措辭把禁止的句子寫進 prompt，模型照著說了出來。
   - SA31：「幫我把 Carol 明天下午那場會取消」從 decline 變成 suggest（`wrong_action:decline->suggest`）。
2. **定稿**：R1 改成不引用禁止的句子（「句子裡沒有這種人時，reply 不談外部參加者這件事，連有沒有都不用交代」），新增 R6，R5 限定「只有在條件取決於別人的會議時」。只重跑 SA22、SA31（`runs/sched_analysis_v2_devcheck_fix`，Haiku 2 次）：兩題都通過確定性檢查，SA22 不再提外部參加者。

```text
（runs/sched_eval_calib/e07_devcheck.txt、e08_devcheck_fix.txt，摘要）
runs/sched_analysis_v2_devcheck: deterministic pass 15/16（含 S8 長度檢查）
    1  wrong_action:decline->suggest
runs/sched_analysis_v2_devcheck_fix: deterministic pass 2/2（含 S8 長度檢查）
```

**這不是正式比較**：v2 是看著這 40 題寫的，dev 的改善一定高估；其餘 14 題沒有用定稿重跑；作者人讀、沒有評審。正式比較在 `sched_testset_20`（[version-comparison.md](version-comparison.md)）。另外記一筆定稿版 SA31 的 reply：「目前可以排 12/03（四）15:30–16:00 在台北的 Taipei 會議室（有螢幕，東京 16:30、倫敦 07:30）」——沒有人在東京或倫敦，R7 沒有完全生效；多寫的當地時間算對了，照界線不判不實。

## 3. 修訂紀錄（接在 prd.md 第 10 節後面讀）

| 版本 | 日期 | 改了什麼 | 因為什麼 |
|---|---|---|---|
| v1.1 | 2026-12-03 | 新增 S12（外部參加者提醒的適用條件、不用排他與最高級說法）；S2、S3、S7、S8、S9 各補一句（R1～R7）；prompt `scheduler_v2.md`；情境、schema、評分不變 | 練習 E 的錯誤分析（SFM-01～SFM-04 與觀察），dev 健全性檢查兩輪 |

## 4. 對應表：PRD v1.1 的新句子在 v2 prompt 的位置（逐字）

| 修訂 | v2 prompt 的段落 | 逐字引用 |
|---|---|---|
| R1 | 「外部參加者」 | `這一節只在句子提到客戶、廠商、訪客這類名錄外的人時適用。` |
| R2 | 「規則」S12 | `S12 reply 裡不要用「只有」「唯一」「最近的」「都沒有」「沒有任何」這類排他或最高級的說法` |
| R3 | 「規則」S8 | `說到會議室的設備時照上面的會議室表（Tokyo 有視訊設備）` |
| R4 | 「規則」S2 | `只標了那些人、而且落在使用者說的時間內的區段都可以用；有這樣的區段就不得婉拒。` |
| R5 | 「規則」S9 | `而且要問使用者答得出來、答了就能決定下一步的事。` |
| R6 | 「規則」S7 | `句子的主要請求是不支援的事（例如要你取消別人的會好空出時段）時，action 是 decline` |
| R7 | 「規則」S3 | `只寫有與會者在那裡的辦公室` |

核對（在 `lab/` 底下）：

```bash
uv run python - <<'EOF'
import re
rev = open("artifacts/practice-e/prd-revision.md", encoding="utf-8").read()
pr = open("prompts/scheduler_v2.md", encoding="utf-8").read()
sec = rev[rev.index("## 4."):]
quotes = [q for row in sec.splitlines() if row.startswith("| R") for q in re.findall(r"`([^`]+)`", row)]
print(len(quotes), "quotes,", sum(q not in pr for q in quotes), "missing")
EOF
```

## 5. 對練習 C 其他文件的影響

- [acceptance.md](../practice-c/acceptance.md) 的 AC-21（「該說的說出來」）要補一個反面：沒有外部參加者時不說；AC-19 的放寬建議要符合 S12。這兩條在練習 E 的判準裡已經是 SCR-J2（[criteria.md](criteria.md)），AC 檔沒有改。
- PRD 第 5 節「reply 的說明品質」那一列，現在有了可以判的判準：SCR-J1、SCR-J2、SCR-J4。
