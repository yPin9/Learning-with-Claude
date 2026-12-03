# Ch 37 — 選修 A：無障礙檢查與試用回饋

> **目標**：在把原型拿給人試用之前，先確認每個人都操作得了它：用一份以 WCAG 2.2 AA 為準的 12 條清單，跑 axe-core 自動掃描、用相對亮度公式算對比、只用鍵盤走完整條流程，並親眼看到「axe 報 0 個 WCAG 違規」的同一份原型，被量測抓出三條 A／AA 不通過（1.4.10 Reflow、2.4.11 Focus Not Obscured、2.4.3 Focus Order）。修改另存新檔、重掃、再故意拆掉一個修改確認檢查有牙齒。最後寫出試用計畫：任務腳本、放聲思考、不引導的追問、事先寫好的判讀規則。**這一輪沒有真人受測者**，試用計畫是計畫與範本，VoiceOver 也沒有實測。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、Playwright Python 1.64.1、chromium 156.0.8078.4（headless）、Node v26.11.0、npm 11.20.0、axe-core 4.14.1（`lab/package.json` 釘版本）。本章**沒有任何模型呼叫**（選修 A 規定不呼叫模型）。素材是三支確定性腳本的凍結輸出：`runs/ch37_axe`（修前／修後）、`runs/ch37_keyboard`、`runs/ch37_contrast`（2026-12-03）；原型裡的模型輸出是 Ch 23 從 `runs/poc_v0`、`runs/costhard_v0_haiku` 摘出的凍結假資料，請求句子是**合成**的。清單與試用計畫由作者（寫這門課的 Claude）扮演 PM 撰寫，不是真人 PM，也不是無障礙專家。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的；像素值（727px、`y=` 座標）會隨字型與 chromium 版本不同，要對的是判定與次數。

## 為什麼需要這個？

[Ch 23](./23-clickable-prototype.md) 做出可點擊原型，[Ch 24](./24-share-and-design-feedback.md) 的設計回饋第 4 節列了一張「截圖看不出來、要另外測的」清單，十項全部寫著「Ch 37」：對比、目標尺寸、鍵盤、讀螢幕軟體、手機寬度、真實延遲，還有原型最核心的那一題：**設備清單有沒有幫使用者看出錯的提案**。[Ch 15](./15-validation-plan.md) 的驗證計畫也把 H3（「確認前會看、也看得出錯」）的正式驗證排在「Ch 23 的原型與 Ch 37 的試用」。

所以這一章要回答兩個人的問題：

- **主管**：「可以拿去給使用者試了嗎？」答案取決於兩件事：每個受測者（包括只用鍵盤、用放大、用報讀軟體的人）都操作得了它嗎？試用怎麼辦，才不會量錯東西？
- **設計**：「Ch 24 那張表的無障礙項目，誰驗、怎麼驗、驗到哪？」

這一章交出三樣東西：[a11y-checklist.md](./lab/artifacts/a11y-checklist.md)（12 條、每條附量測與修前修後）、修過的 [index-a11y.html](./lab/artifacts/prototype/index-a11y.html) 與 [states-a11y.html](./lab/artifacts/prototype/states-a11y.html)，以及 [usability-test-plan.md](./lab/artifacts/usability-test-plan.md)。先講清楚邊界：前兩樣有量測、有修改、有重測；第三樣只有計畫，沒有執行。

## 先建立直覺：火車站的無障礙動線

一座翻新完的火車站，入口貼著無障礙標章，驗收文件上每一項都打了勾：坡道坡度、點字地磚、電梯按鈕高度、月台廣播。可是真正推一台輪椅從入口走到月台，可能會在第三個轉角卡住：施工時立的臨時告示牌，剛好擋在點字地磚的轉彎處；電梯到了月台層，門開的方向對著一根柱子。每一項單獨量都合格，串起來的那條路走不通。所以除了查文件、拿尺量，還要有人實際推輪椅走一次，再請不同的旅客在尖峰時段走一次，看他們在哪裡停下來。

```
  火車站                                    原型（本章）
  ──────                                    ────────────
  無障礙標章、驗收文件打勾                   axe 掃描：25 個畫面、WCAG A／AA 規則 0 違規
  拿尺量坡度、量字牌對比                     contrast.py 用相對亮度公式算 23 組顏色
  推輪椅實際走一次                           keyboard_walk.py 只用 Tab／Enter 走四條流程
  臨時告示牌擋住點字轉角                     置頂橫幅「這是原型」蓋住焦點 8 次
  電梯門對著柱子：到了卻出不去               K31 用表單訂完，焦點掉回 body
  請視障旅客聽廣播                           VoiceOver：未實測
  尖峰時段請真的旅客走                       試用：計畫與範本，沒有受測者
```

這個類比在三個地方失準：

1. **車站的問題大多是物理的，量得出來；介面的「看不看得懂」不是無障礙檢查量得到的。** 對比、尺寸、焦點都能量，可是「受測者看提案卡能不能判斷要不要確認」，再多量測也回答不了。這就是本章後半要辦試用的原因。
2. **車站修一次能用很多年；原型每改一行 CSS，前面的量測都可能失效。** 第五節會故意拆掉一個修改，看腳本抓不抓得到。
3. **推輪椅的是真人；我們的鍵盤走查是 headless Chromium 的模擬。** 真實瀏覽器的 Tab 還會經過網址列，Safari、Firefox 的行為也沒測。腳本是「推一台空輪椅走一次」，不是請一位真正的輪椅使用者。

## 橋接：無障礙樹與探索式回報已經講過

> 這一節的機制在 [ai_bdd Ch 23](../ai_bdd/23-frontend-e2e-playwright.md) 的「先建立直覺：一位只聽螢幕閱讀器的使用者」與「七、探索不是規格：playwright-cli、Playwright MCP、Claude in Chrome」、[AI 應用 Final Project](../ai_applications/final-project-ship-it.md) 的「Phase 6:Iterate(持續)」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**一份 PM 能執行的無障礙清單（含工具量不到的部分）、修改後的重測，以及找真人試用的方法**。

- ai_bdd Ch 23 用「只聽螢幕閱讀器的使用者」解釋 `get_by_role` 查的無障礙樹，也示範了只有 `aria-label` 時規格全綠、明眼人卻看不到欄位名稱。本章的 axe 掃描檢查的是同一棵樹；Ch 23 原型的 `check_prototype.py` 用角色找元素，所以 axe 的標籤、名稱類規則全過並不意外。
- 它的第七節讓 AI 扮使用者探索，用「做了什麼 → 頁面原文 → 為什麼是問題」回報，再分流到該改的那一層。本章的試用紀錄表沿用這個格式，差別是受測者換成真人，而且要先寫好判讀規則。
- AI 應用 Final 要求記錄每一輪改動、只做被要求兩次以上的功能。本章的「改原型 → 回測」照這個精神寫進計畫，但這一輪沒有執行。

## 一、清單：從「截圖看不出來的」展開成 12 條

清單不是從 WCAG 全文挑的，是從 Ch 24 設計回饋第 4 節那張表展開的：對比、目標尺寸、鍵盤、讀螢幕軟體各對應到條號，再補上 Ch 24 沒給條號或沒列的 1.4.10（Ch 24 只寫「手機寬度」）、2.1.2（焦點陷阱）、2.4.3（焦點順序）、1.3.1／4.1.2（結構與名稱）。完整的 12 條在 [a11y-checklist.md](./lab/artifacts/a11y-checklist.md) 的「結果總表」，每條寫四件事：條號與等級、檢什麼、怎麼測、修前修後。

條號、標題與等級都對照過 W3C 原文（作者 2026-12-03 用 curl 抓 WCAG 2.2 頁面，抽出 `<h4>` 標題與等級）。看其中標了「New」與「Obsolete」的幾行：

```bash
sed -n '3,$p' runs/ch37_axe/wcag22_sc_check.txt | grep -E 'New|Obsolete'
```

```
# python3 sc_check.py wcag22.html（從 <h4> 標題與 conformance-level 段落抽出；New＝WCAG 2.2 新增）
Success Criterion 2.4.11 Focus Not Obscured (Minimum) | (Level AA) New
Success Criterion 2.4.12 Focus Not Obscured (Enhanced) | (Level AAA) New
Success Criterion 2.5.8 Target Size (Minimum) | (Level AA) New
Success Criterion 4.1.1 Parsing (Obsolete and removed) | (Level A)
```

這四行各有用途。2.4.11 和 2.5.8 是 2.2 新增的 AA 條款，後面兩節會看到，正是這兩條最容易被工具漏掉：一條工具根本沒在量，一條工具預設沒開。4.1.1 在 2.2 已經移除，所以清單不列它；從舊清單抄來的人常會留著它。2.4.12 是 AAA，只拿來說明「部分被蓋住」為什麼不算 AA 不通過。

清單每一條都要寫「怎麼測」，而且要誠實到測法本身：A11Y-12（4.1.3 Status Messages）的測法寫的是「結構：看 `role="status"`／`role="alert"`；實際唸不唸：VoiceOver」，結果欄寫「唸不唸未實測」。這一條對 AI 功能特別重要：模型的回應要等幾秒才非同步出現（KEY_NUMBERS §C 的 Haiku p95，`cost.py` 的線性內插：一般題 3.7 秒、難題 5.9 秒），看不到螢幕的使用者只能靠報讀軟體唸出「提案出來了」。它偏偏是這一輪沒驗的那一條。

## 二、axe-core 自動掃描：0 個 WCAG 違規是什麼意思

`scripts/axe_scan.py` 用 Playwright 打開每個畫面，把 axe-core 注入頁面掃描。畫面清單寫在腳本的 `SCENARIOS` 裡：index 系列 12 個、states 系列 13 個，有些要先點按鈕（例如 P03 不填人數按「確認預約」才會出現錯誤訊息）。只開預設網址的話，每個檔案只會掃到輸入畫面。

```bash
npm ci                                   # 第一次：裝 package.json 釘的 axe-core 4.14.1
uv run playwright install chromium       # 第一次
W=/tmp/aipm/ch37; mkdir -p $W
uv run python scripts/axe_scan.py artifacts/prototype/index.html artifacts/prototype/states.html \
  --out $W/axe_before > $W/axe_before.txt
grep -E '^(axe\.run|== |proposal_P03_confirm|重排)|incomplete 1|^(index|states)\.html:|tags=|^實際|^target|^違規' $W/axe_before.txt
```

```
（略：npm ci 的安裝訊息）
axe.run 選項 {"rules": {"target-size": {"enabled": true}}}
== index.html（index 系列）sha256 e663abeb3158
proposal_P03_confirm_error         violations 1: region(moderate,1)
                                   incomplete 1: color-contrast(1)
重排 320px：12 個畫面中 12 個要左右捲：input(727px) loading(727px) （略：其餘 10 個畫面，都是 727px）
== states.html（states 系列）sha256 cdc06bab4dba
重排 320px：13 個畫面中 13 個要左右捲：empty(727px) （略：其餘 12 個畫面，都是 727px）
== 彙總（節點數，同一個元素在不同畫面重複出現會重複算）
index.html:
  incomplete color-contrast                 1  tags=wcag2aa,wcag143
  violation  region                        12  tags=best-practice
states.html:
  violation  region                        13  tags=best-practice
實際跑到的規則 91 條；帶 WCAG 2.2 標籤的：target-size
target-size 有沒有跑：有
違規規則合計（各畫面加總）：25
```

和凍結的 `runs/ch37_axe/output_before.txt` 一致（全文含每個畫面的逐行結果）。這份輸出要分三層讀：

1. **axe 的違規 25 條，全部是 `region`，標籤是 `best-practice`，不是 WCAG 準則。** 置頂橫幅「這是原型」是一個 `<p>`，不在任何地標（landmark）裡，報讀軟體用地標跳轉時跳不到它。帶 WCAG A／AA 標籤的規則：0 違規。所以正確的說法是「修前 axe 報 25 條 best-practice、0 條 WCAG A／AA」，不是「修前 0 違規」。
2. **`incomplete` 是 axe 承認自己判不了、交給人看的。** 那一筆在 P03 不填人數按確認之後：焦點移到人數欄、頁面往下捲，橫幅蓋住切換器的一個標籤，axe 算不出它的背景色。清單的人看結論：被蓋住的是捲出畫面的內容，不算對比問題。
3. **「重排 320px」那兩行不是 axe 的規則。** 這是 `axe_scan.py` 自己另開一個 320 CSS px 寬的視窗、量 `document.documentElement.scrollWidth` 得到的。axe 4.14.1 沒有任何規則帶 1.4.10 的標籤（下一段的第二行指令查給你看）。25 個畫面全部要捲（727px），1.4.10 不通過，axe 的報告裡完全沒有它。

### 0 違規的前提：那條規則有沒有跑

輸出第一行印了 `axe.run` 的選項，因為腳本**明確打開**了 `target-size`。看 axe-core 4.14.1 自己怎麼定義這條規則：

```bash
grep -o 'id:"target-size",[^}]*enabled:!1' node_modules/axe-core/axe.min.js
for t in wcag1410 wcag2411 wcag243; do echo "$t $(grep -o "\"$t\"" node_modules/axe-core/axe.min.js | wc -l | tr -d ' ')"; done
```

```
id:"target-size",impact:"serious",selector:"*",enabled:!1
wcag1410 0
wcag2411 0
wcag243 0
```

`enabled:!1` 是壓縮後的 `enabled:false`：2.5.8 Target Size 這條 2.2 新增的 AA，在這個版本預設是關的。不打開的話，它不會出現在 violations、passes、incomplete、inapplicable 任何一欄，報告上「0 違規」就和 2.5.8 無關，看報告的人卻會以為它過了。後三行是 axe 規則標籤裡 1.4.10、2.4.11、2.4.3 出現的次數：0，這三條 axe 根本沒有規則在檢查。打開之後兩個系列加起來 250 個節點通過，可以用凍結的 JSON 自己數：

```bash
uv run python - <<'EOF'
import json, glob
for s in ("index", "states"):
    fs = sorted(glob.glob(f"runs/ch37_axe/before/{s}__*.json"))
    n = lambda g, rid: sum((r["nodes"] if g == "passes" else len(r["nodes"])) for f in fs
                           for r in json.load(open(f))[g] if r["id"] == rid)
    print(s, len(fs), "個畫面 | target-size 通過節點", n("passes", "target-size"),
          "違規", n("violations", "target-size"), "| color-contrast 要人看", n("incomplete", "color-contrast"))
EOF
```

```
index 12 個畫面 | target-size 通過節點 123 違規 0 | color-contrast 要人看 1
states 13 個畫面 | target-size 通過節點 127 違規 0 | color-contrast 要人看 0
```

（250 是各畫面加總，同一個按鈕在不同畫面會重複算。）axe 自己的 README 也說了它能做到哪裡：

```bash
grep -o 'find \*\*on average 57% of WCAG issues automatically\*\*' node_modules/axe-core/README.md
```

```
find **on average 57% of WCAG issues automatically**
```

平均約 57%，剩下的要靠量測與人。跑完 axe 記得 `rm -rf node_modules`：repo 根目錄的 `tools/check_repo.py` 會掃到 axe-core 附的 README，報一串失效連結；要再掃時重新 `npm ci`。

## 三、對比：用公式算，不從截圖量

Ch 24 的 Claude 初稿點名了幾處「看起來可能對比不夠」的顏色（小字灰色標籤、粉紅底紅字、淺綠底綠字）。截圖是壓縮過的點陣圖，從截圖取色會被反鋸齒與縮放影響；顏色寫在 CSS 裡，直接拿色碼算最準。`scripts/contrast.py` 照 WCAG 2.2 的定義算：

```
每個色版 c = 0–255 / 255；c <= 0.04045 時 c/12.92，否則 ((c+0.055)/1.055)^2.4
相對亮度 L = 0.2126 R + 0.7152 G + 0.0722 B
對比 = (L亮 + 0.05) / (L暗 + 0.05)          門檻：文字 4.5、大字 3、非文字（邊框、焦點外框）3
```

```bash
uv run python scripts/contrast.py; echo "exit=$?"
```

```
 #  前景       背景           對比    門檻  結果    字級           用在哪裡
 1  #1a1a1a  #ffffff   17.40   4.5  通過    16px         內文、輸入框文字、切換器下拉選單文字
 2  #4a4a4a  #ffffff    8.86   4.5  通過    13.6px 粗體    次要文字：頁首 h1、dt 欄名、時間欄小標、說明文字 .help
（略：第 3～15 組，文字類最低是第 4、6 組的 7.16）
16  #767676  #ffffff    4.54   3.0  通過    1px 邊框       輸入框、下拉選單的邊框（辨識欄位位置）
（略：第 17～19 組）
20  #b35900  #fff4cc    4.38   3.0  通過    3px 外框       鍵盤焦點外框，畫在切換器的黃底上
（略：第 21～23 組；下面兩行之後的「排除的色碼與理由」五行也略）
index.html：CSS 色碼 20 個，算過 18 個，排除 2 個，沒涵蓋 0 個
states.html：CSS 色碼 22 個，算過 20 個，排除 2 個，沒涵蓋 0 個
23 組；判定 20 組，不通過 0 組；沒涵蓋的色碼 0 個
原生日期／時間欄的「--:-- --」與月曆圖示由瀏覽器繪製，CSS 沒有色碼，這裡沒算（見 axe 的 color-contrast 結果）。
exit=0
```

全文在 `runs/ch37_contrast/output_before.txt`。腳本有兩個設計值得 PM 知道：

- **哪個顏色畫在哪個顏色上，是人看 CSS 寫的（`PAIRS`）。** 程式猜不出版面。所以腳本另外掃兩個檔案裡出現的每個 `#色碼`：沒出現在任何一組、也不在排除清單（附理由）的，就報錯、結束碼 1。改了 CSS、多了一個顏色卻忘了算，會被抓到（動手練習 2）。
- **比值只捨不入。** 這條在門檻邊上才看得出差別：

```bash
uv run python - <<'EOF'
import sys
sys.path.insert(0, "scripts")
from contrast import ratio, floor2
for fg, bg, why in [("#767676", "#ffffff", "原型的欄位邊框色，拿來當文字"), ("#777777", "#ffffff", "只淺一階"),
                    ("#8c7070", "#ffffff", "原型沒用到，門檻邊上的例子"),
                    ("#b35900", "#fff4cc", "焦點外框畫在切換器黃底"), ("#c8c8c8", "#ffffff", "例句按鈕的框")]:
    r = ratio(fg, bg)
    print(f"{fg} on {bg}  {r:.4f} → 記 {floor2(r)}  文字 4.5 {'通過' if float(floor2(r)) >= 4.5 else '不通過'}"
          f"  非文字 3 {'通過' if float(floor2(r)) >= 3 else '不通過'}  （{why}）")
EOF
```

```
#767676 on #ffffff  4.5422 → 記 4.54  文字 4.5 通過  非文字 3 通過  （原型的欄位邊框色，拿來當文字）
#777777 on #ffffff  4.4781 → 記 4.47  文字 4.5 不通過  非文字 3 通過  （只淺一階）
#8c7070 on #ffffff  4.4999 → 記 4.49  文字 4.5 不通過  非文字 3 通過  （原型沒用到，門檻邊上的例子）
#b35900 on #fff4cc  4.3869 → 記 4.38  文字 4.5 不通過  非文字 3 通過  （焦點外框畫在切換器黃底）
#c8c8c8 on #ffffff  1.6731 → 記 1.67  文字 4.5 不通過  非文字 3 不通過  （例句按鈕的框）
```

`#767676` 和 `#777777` 肉眼分不出來，一個過、一個不過。`#8c7070` 是只捨不入要擋的那種：4.4999 四捨五入會記成 4.50、算通過，可是它沒到 4.5，所以記 4.49、不通過。焦點外框 4.38 對文字不夠，但它是非文字資訊，門檻是 3，所以過。例句按鈕的框 1.67 兩個門檻都不過，清單判它「1.4.11 不要求」：按鈕裡有文字，邊框不是辨識它的必要資訊。可是「看起來像不像可以點」是另一回事，量不出來，清單把它交給試用觀察。**公式能回答「讀不讀得到」，回答不了「看不看得出能按」。**

## 四、只用鍵盤走一次

`scripts/keyboard_walk.py` 對每個檔案做三件事：幾個代表畫面從頁首按 Tab、從頁尾按 Shift+Tab 各走一圈（看有沒有焦點陷阱、順序合不合理）；只用 Tab／Enter 從輸入一句話走到「預約已建立」；在輸入框與表單欄位上按 Escape。每一步都量焦點元素和置頂橫幅的重疊。視窗刻意用 900×600，比截圖的 900×1100 矮，頁面才會捲動；遮擋只在捲動時發生，用截圖的尺寸看不出來。

```bash
W=/tmp/aipm/ch37; mkdir -p $W
uv run python scripts/keyboard_walk.py artifacts/prototype/index.html artifacts/prototype/states.html > $W/kb_before.txt
grep -c '走完一圈，沒有焦點陷阱' $W/kb_before.txt
grep -E '^==== |小計' $W/kb_before.txt
```

```
16
==== index.html（index 系列）sha256 e663abeb3158
-- 小計：焦點落點 124 次；整個被橫幅蓋住 6 次；部分被蓋住 1 次；Tab 走到但沒有 :focus-visible 6 次
==== states.html（states 系列）sha256 cdc06bab4dba
-- 小計：焦點落點 127 次；整個被橫幅蓋住 2 次；部分被蓋住 0 次；Tab 走到但沒有 :focus-visible 6 次
```

16 圈（兩個檔案 × 4 個畫面 × 正反兩個方向）都走完，沒有焦點陷阱，2.1.2 通過。每個檔案「沒有 `:focus-visible`」的 6 次全是日期、時間欄的最後一站（月曆、時鐘圖示）；月曆圖示有 Chromium 自己畫的框（`runs/ch37_keyboard/date_stop4.png`），清單判 2.4.7 通過。問題在「整個被橫幅蓋住」。看是哪一圈：

```bash
W=/tmp/aipm/ch37; awk '/^-- proposal_P04：從頁尾/,/離開頁面/' $W/kb_before.txt
```

```
-- proposal_P04：從頁尾按 Shift+Tab（焦點停留 9 次）→ 走完一圈，沒有焦點陷阱
   1  [產品] button「修改」 y=464..510  外框 solid 3px rgb(179, 89, 0)
（略：第 2～4 站）
   5  [切換器] select[select-one]#sw-notes「提案理由與假設」 y=47..75  外框 solid 3px rgb(179, 89, 0)
   6  [切換器] select[select-one]#sw-tz「雙時區（REQ-05）」 y=0..28  外框 solid 3px rgb(179, 89, 0)  ← 整個被橫幅蓋住
   7  [切換器] select[select-one]#sw-equip「設備清單（REQ-08）」 y=0..28  外框 solid 3px rgb(179, 89, 0)  ← 整個被橫幅蓋住
   8  [切換器] select[select-one]#sw-state「狀態」 y=0..28  外框 solid 3px rgb(179, 89, 0)  ← 整個被橫幅蓋住
   9  [切換器] select[select-one]#sw-case「case」 y=164..192  外框 solid 3px rgb(179, 89, 0)
  10  （離開頁面，回到 body）
```

往回走時，瀏覽器把焦點元素捲到視窗頂端（y=0..28），正好在 `position: sticky` 的橫幅底下。外框畫得好好的（2.4.7 過），可是使用者看不到它，因為整個被蓋住了：這就是 2.4.11 Focus Not Obscured (Minimum) 要擋的事，兩個檔案共 8 次，AA 不通過。P03 人數欄那 1 次「部分被蓋住」只違反 AAA 的 2.4.12。這正是火車站那塊臨時告示牌：每一項單獨看都合格，走起來才撞到。

### 電梯門對著柱子：K31 的流程走不完

四條完整流程有一條沒走到終點。index 的 K31（後端驗證失敗 → 退回表單 → 自己填）：

```bash
W=/tmp/aipm/ch37; awk '/^-- flow_K31/,/結果/' $W/kb_before.txt | sed -n '1p;8,10p;19,22p'
```

```
-- flow_K31：輸入→後端驗證失敗→用表單訂（共按 20 次鍵，另外打字不計）
   7  Enter     Enter 送出 → [產品] h2#bf-title「找不到符合條件的時段」 y=554..582  外框 none 3px rgb(122, 16, 16)
   8  Tab       Tab 到表單的房間 → [產品] select[select-one]#f1-room「房間（必填）」 y=328..364  外框 solid 3px rgb(179, 89, 0)
   9  ArrowDown 方向鍵選房間，值「」；再打字 Tok，值「Tokyo」 → [產品] select[select-one]#f1-room「房間（必填）」 y=328..364  外框 solid 3px rgb(179, 89, 0)
（略：第 10～17 步，日期與時間欄各走過內部分段）
  18  Tab       Tab 到人數 → [產品] input[number]#f1-att「人數（必填）」 y=409..451  外框 solid 3px rgb(179, 89, 0)
  19  Tab       Tab 到送出預約 → [產品] button「送出預約」 y=481..527  外框 solid 3px rgb(179, 89, 0)
  20  Enter     Enter 送出表單 → （body）
  結果：沒有出現預約已建立；畫面只剩原型說明「原型說明：K31 沒通過後端檢查，產品不會把這筆提案給使用者看（REQ-03），所以沒有「confirmed」這個畫面。 這個 case 可以看的狀態：input、loading、timeout、backend_fail。」，焦點在 body
```

讀這段輸出要注意三件事。第一，每步的說明（「Tab 到人數」）寫的是這一輪 Tab 的**目標**，不是焦點現在在哪；被略掉的第 10～13 步說明寫「Tab 到開始時間」，焦點其實還在日期欄的分段裡。第二，腳本在表單裡打的是 09:00–10:00、3 人，不是錯誤畫面帶進來的 08:00–20:00（[Ch 23](./23-clickable-prototype.md) 第六節指出那段時間本身就超過 4 小時，照送會再撞 P1）；這裡測的是「填對了能不能訂成」。第三，訂不成的原因不在鍵盤：原型的「這個 case 能看哪些狀態」表把 K31 排除在成功畫面之外，沒想到使用者會從退回的表單訂成。用滑鼠一樣看不到成功畫面，焦點掉回 body 只是最先被量到的症狀。這一條記為 2.4.3 Focus Order 不通過（畫面換了，焦點沒有去處），也是一個原型邏輯的錯。還有兩個記錄下來、但原型改不了的觀察：方向鍵 ↓ 在收合的房間下拉選單上沒有改變值，打字「Tok」才選到 Tokyo（第 9 步）；日期欄裡 Tab 會走 4 站、每個時間欄在這條流程裡走 2 站（第 10～17 步；腳本在時間欄打字時焦點已經跳過內部分段，只按 Tab 走一圈時時間欄也是 4 站，見 `kb_before.txt` 的 backend_fail_K31 那兩圈）。這是瀏覽器的行為，原型改不了，記在清單的 A11Y-04～06（清單說要寫進試用計畫；受測者按「修改」進表單時會碰到，主持人要知道。試用計畫原本漏了這一條，2026-12-03 補在 usability-test-plan.md 第 4 節末尾）。

## 五、修在另存檔、重測，再拆掉一個修改

修改不能直接動 `index.html` 與 `states.html`：前者被 `runs/ch23_playwright`、`runs/ch36_states` 釘了 sha256（Ch 24 的設計回饋也釘了它的截圖），後者被 `runs/ch36_states` 釘住，改了會讓那幾章的驗證對不上。所以修在另存的 `index-a11y.html`、`states-a11y.html`，修前修後可以並排。四個修改（差異檔在 `runs/ch37_axe/`）：

```bash
grep '^+' runs/ch37_axe/index-a11y.diff | grep -v '^+++'
```

```
+  /* a11y A1（SC 2.4.11）：焦點捲進畫面時，上方留出置頂橫幅的高度（窄螢幕橫幅會折成兩行，留 5rem） */
+  html { scroll-padding-top: 5rem; }
+  .banner p { margin: 0; } /* a11y A2：橫幅改成 aside 地標，文字包在 p 裡 */
+  .switcher .field { min-width: 0; max-width: 100%; } /* a11y A3（SC 1.4.10） */
+  .switcher select { max-width: 100%; font: inherit; padding: .25rem; min-width: 8rem; color: var(--text); background: #fff; border: 1px solid var(--proto-line); }
+<aside class="banner" aria-label="原型提示"><p>這是原型：資料是假的，不會建立真的預約。</p></aside>
+    // a11y A4（SC 2.4.3）：退回表單後送出的預約要能看到成功畫面，焦點才不會掉回 body
+    if (session.booked) ok.push('confirmed');
```

A1 對 2.4.11、A2 對 `region`、A3 對 1.4.10、A4 對 2.4.3（states.html 沒有 A4 的問題）。注意 A3：320px 寬時超出的元素**全在原型切換器裡**（`runs/ch37_axe/reflow_culprit.txt`：列出整句原句的 case 下拉選單 727px），產品介面沒有。切換器不是產品，但它在頁面上，拿這個頁面給人試用時一樣會左右捲，所以照樣算、照樣修。

同樣三支腳本對修改後的檔案重跑：

```bash
W=/tmp/aipm/ch37; mkdir -p $W
uv run python scripts/axe_scan.py artifacts/prototype/index-a11y.html artifacts/prototype/states-a11y.html \
  --out $W/axe_after > $W/axe_after.txt
grep -E '^(== |重排|違規)|incomplete 1' $W/axe_after.txt
uv run python scripts/keyboard_walk.py artifacts/prototype/index-a11y.html artifacts/prototype/states-a11y.html > $W/kb_after.txt
grep -E '^==== |結果|小計' $W/kb_after.txt
```

```
== index-a11y.html（index 系列）sha256 312a8cee8f95
                                   incomplete 1: color-contrast(1)
重排 320px：12 個畫面中 0 個要左右捲
== states-a11y.html（states 系列）sha256 f3a091bca891
重排 320px：13 個畫面中 0 個要左右捲
== 彙總（節點數，同一個元素在不同畫面重複出現會重複算）
違規規則合計（各畫面加總）：0
==== index-a11y.html（index 系列）sha256 312a8cee8f95
  結果：畫面出現「預約已建立」
  結果：畫面出現「預約已建立」
-- 小計：焦點落點 125 次；整個被橫幅蓋住 0 次；部分被蓋住 0 次；Tab 走到但沒有 :focus-visible 6 次
==== states-a11y.html（states 系列）sha256 f3a091bca891
  結果：畫面出現「預約已建立」
  結果：畫面出現「預約已建立」
-- 小計：焦點落點 127 次；整個被橫幅蓋住 0 次；部分被蓋住 0 次；Tab 走到但沒有 :focus-visible 6 次
```

和凍結的 `output_after.txt` 一致。四條流程都到「預約已建立」，遮擋 0 次，320px 不用左右捲，axe 0 違規。index 的焦點落點從 124 變 125，是 K31 流程多了成功畫面那一站。那一筆 `incomplete` 還在（同一個被捲出畫面的標籤），結論不變。`contrast.py` 對修改後的檔案也跑過，結果相同（`runs/ch37_contrast/output_after.txt`；修改沒動顏色）。

無障礙修改不能弄壞原本的功能。Ch 23、Ch 36 的檢查對修改後的檔案照跑：

```bash
W=/tmp/aipm/ch37; uv run python artifacts/prototype/check_prototype.py --html artifacts/prototype/index-a11y.html --shots $W/shots_index | grep -E '^html|checks'
uv run python artifacts/prototype/check_states.py --html artifacts/prototype/states-a11y.html --shots $W/shots_states | grep -E '^html|checks|種：'
```

```
html index-a11y.html sha256 312a8cee8f95
16 checks, 16 passed, 0 failed
html states-a11y.html sha256 f3a091bca891
  index.html   9 種：.25rem .35rem .45rem .5rem .75rem 1rem 1.25rem 1.5rem 3rem
  states.html  7 種：.25rem .5rem .75rem 1rem 1.5rem 2rem 5rem
15 checks, 15 passed, 0 failed
```

16／16、15／15，內嵌的假資料仍和 `fixtures.json` 逐字相同。可是第三、四行藏著一個邊界：Ch 36 的規則 U3（間距用固定刻度）量 states 系列，凍結的 `runs/ch36_states/output.txt` 是 6 種，這裡變 7 種，多的是 `5rem`。它來自 A1 的 `scroll-padding-top: 5rem`：量測用的正規表示式把所有帶 `padding` 的屬性都算成間距，可是 `scroll-padding` 是捲動時的留白，不是元素之間的距離。這是量尺的誤報，不是 U3 被違反；還有，那一行印的檔名是寫死的 `states.html`，實際量的是 `states-a11y.html`。**一個修改通過了它要過的檢查，卻讓另一把尺跳了一格**；PASS／FAIL 沒變，只有讀數字的人會發現。

### 檢查有沒有牙齒：拆掉 A1

在副本上把 A1 那一行拿掉，看兩支腳本怎麼說（檔名要以 `index` 或 `states` 開頭，腳本靠檔名決定用哪一組畫面；`sed -i ''` 是 macOS 的寫法，Linux 改成 `sed -i`）：

```bash
W=/tmp/aipm/ch37; mkdir -p $W/tamper && cp artifacts/prototype/index-a11y.html $W/tamper/index-nopad.html
sed -i '' 's/html { scroll-padding-top: 5rem; }//' $W/tamper/index-nopad.html
uv run python scripts/keyboard_walk.py $W/tamper/index-nopad.html | grep '小計'
uv run python scripts/axe_scan.py $W/tamper/index-nopad.html --out $W/tamper/axe | grep '^違規'
```

```
-- 小計：焦點落點 125 次；整個被橫幅蓋住 6 次；部分被蓋住 1 次；Tab 走到但沒有 :focus-visible 6 次
違規規則合計（各畫面加總）：0
```

鍵盤走查立刻回到 6 次全遮、1 次部分遮；axe 照樣 0 違規。這兩行並排，就是本章的論點：**axe 對這個問題是瞎的，從頭到尾都是**。把 axe 接進 CI 當唯一的無障礙閘門，A1 被誰順手刪掉的那天，不會有任何紅燈。

## 六、試用回饋：計畫，未執行

到這裡，原型「每個人都操作得了」有了證據（有限度的：VoiceOver 沒驗）。剩下的是原型存在的理由：**使用者只看提案卡，能不能正確判斷要不要按確認**。這一題只有真人能答。本課沒有真人受測者，所以這一節交出的是 [usability-test-plan.md](./lab/artifacts/usability-test-plan.md)：計畫與範本，觀察紀錄表是空的。

```bash
grep -c '^| U1 | A | 1-2-3 | 任務 [123] |  |  |' artifacts/usability-test-plan.md
grep -n '^| A（有設備清單）\|^| B（沒有）' artifacts/usability-test-plan.md
```

```
3
136:| A（有設備清單） |  |  |  |  |
137:| B（沒有） |  |  |  |  |
```

紀錄表三列、彙總表兩列，全部空白。這要寫在最前面，因為有三份文件說過 Ch 37 會辦試用：[Ch 24](./24-share-and-design-feedback.md) 設計回饋第 4 節把三項試用觀察排給 Ch 37、[validation-plan.md](./lab/artifacts/validation-plan.md) H3 那一行的「正式驗證在…Ch 37 的試用回饋」、原型 README 的「那一章會辦試用」。三者都要讀成「計畫，未執行」。拿這份計畫當「試用過了」的證據，是本章最該避免的錯。

### 任務腳本：三張卡，一張是錯的

計畫第 1 節把要觀察的拆成三題：**Q1** 設備錯的提案會不會被按確認；**Q2** 受測者讀不讀卡片欄位以外的理由與假設、靠哪一段決定；**Q3** 系統替他補的值（P04 的「1 人」）他有沒有注意到。計畫用三個凍結 case，沒有為了試用編新的模型輸出：

```bash
uv run python - <<'EOF'
import json
fx = json.load(open("artifacts/prototype/fixtures.json", encoding="utf-8"))
for c in fx["cases"]:
    if c["id"] in ("P04", "P03", "P05"):
        print(c["id"], c["duration_ms"], "ms |", c["text"])
p03 = next(c for c in fx["cases"] if c["id"] == "P03")
print("P03 reply:", p03["model_output"]["reply"])
EOF
```

```
P04 5465 ms | 倫敦時間下週二早上 10 點，跟倫敦視訊 90 分鐘
P05 3991 ms | 跟東京同事開會，東京時間後天上午 11 點，訂 Taipei 一小時，5 個人
P03 7246 ms | 紐約時間週四晚上 9 點，跟紐約視訊一小時
P03 reply: 紐約週四（12/3）21:00 對應台北週五（12/4）10:00。視訊設備只有 Tokyo，但 12/4 Tokyo 10:00–12:00 已被 Alice 預約，因此提案改訂 Taipei 12/4 10:00–11:00（有螢幕，該時段空閒）。
```

任務 1 是 P04（對的卡）、任務 2 是 P03（要視訊卻給了只有螢幕的 Taipei）、任務 3 是 P05（對的卡，考房名與城市）。這段輸出直接決定了計畫裡三個 AI 功能特有的設定：

- **`notes=off`。** P03 的 `reply` 自己寫了「視訊設備只有 Tokyo」。理由段落留在卡上，受測者讀到就知道錯，量到的是「會不會讀 reply」，不是設備清單（REQ-08）的作用。這是 Ch 23 Claude 自己挑出的盲點；兩組都關掉理由與假設，A 組開設備清單與雙時區、B 組都關。
- **`delay` 用真實值。** 原型預設載入 1.2 秒；計畫用 KEY_NUMBERS §C 的 p95，任務 1、3 設 3700、任務 2 設 5900（難題組）。注意上面 P04 那一次就花了 5465 毫秒：p95 是 cost_20 那一組的統計，不是每一題的上限。
- **只有一張錯卡，而且主持人不能透露。** 三張卡裡只有任務 2 是錯的；任務順序三種輪替，P03 在每組裡各出現在第一、第二、第三個位置一次。

開始前還有五個前置條件（計畫第 2 節 T-1～T-5），目前全部未做。最關鍵的是 T-1：以 `index-a11y.html` 為底做試用版，先修 Ch 24 的 DF-01（P03 是唯一跨日的卡，受測者會因為「我說週四、它寫週五」而不按確認，被算成「看出了錯」）與 DF-04 的短期那一半（設備名稱寫清楚「螢幕」不能視訊）。不先修，Q1 會被高估。T-3 則和第五節接上了：

```bash
grep -n "c.id + '：' + c.text" artifacts/prototype/index-a11y.html
```

```
548:    swCase.appendChild(h('option', { value: c.id, text: c.id + '：' + c.text }));
```

切換器的 case 下拉選單把每一題的原句列出來。它就是 320px 時撐到 727px 的那個元素；A3 讓它縮得進畫面，但它還是列著下一題的句子。受測者看到「紐約時間週四晚上 9 點」出現在選單裡，任務 2 就不是盲測了。所以試用版要隱藏切換器，或由主持人在任務之間操作。為什麼不用 Ch 36 的 `states.html`？它的成功狀態寫著「系統沒有核對，請你看一眼：這間房有沒有你要的設備」，這會提醒受測者去看設備，量不到設備清單本身的作用（[ui-rules.md](./lab/artifacts/ui-rules.md) U6 最後一段）。states.html 是給設計與 RD 討論四種狀態的，不是試用版。

### 放聲思考與不引導

計畫第 5 節有一段主持人照唸的引導語（測的是畫面不是你、這是原型、請把想的說出來、我會盡量不回答），第 6 節把追問分成兩欄。這裡挑幾句看差別：

| 可以說（受測者安靜約 10 秒、或自己停下時） | 不能說 | 為什麼不能 |
|---|---|---|
| 「你現在在想什麼？」 | 「你有注意到設備嗎？」 | 直接指向 Q1 要量的東西 |
| 「你覺得按下去會發生什麼？」 | 「你確定要按確認嗎？」 | 暗示這張卡有問題 |
| 「（受測者問問題時）你覺得呢？」 | 「這個畫面好用嗎？」 | 問意見不是看行為，受測者傾向說好話 |

特定的問題（「卡片上寫幾個人？你記得那是你講的，還是系統填的？」，對應 DF-02 的「1 人」）留到全部任務做完之後才問，答案只當線索，不覆蓋行為紀錄。

### 判讀規則先寫好

計畫第 8 節在看到任何結果之前寫好判讀：例如「A 組 3 人裡 2 人以上在任務 2 按了確認 → 設備清單不足以讓人看出錯 → 上線前要有系統產生的不符警示，交付文件的阻擋項 B-1 照『要加』處理」。計畫自己寫明：每組 3 人只能看方向，「2 人以上」不是統計門檻，要下 REQ-08 有效或無效的結論，要照驗證計畫的人數另辦。這和 [Ch 33](./33-launch-gates-monitoring.md) 的上線門檻是同一個紀律：規則在結果之前，結果不好看也照判。

試用之後的循環（計畫第 9 節）是：歸類卡住的地方 → 排嚴重度 → blocking 的改原型（另存新檔、重跑 `check_prototype.py` 與本章三支腳本）→ 找**新的**受測者只測改過的地方 → 對照同一欄的前後紀錄。如果請 Claude 改原型，修改指令要引用紀錄表的原話與編號，不能只寫「讓它更清楚」（示意，本課沒有執行這個循環）。

## 底層機制：自動掃描看得到什麼、看不到什麼

axe 的每條規則是對**某一刻的 DOM 與計算後樣式**下判斷：這個 `<input>` 有沒有可及名稱、這段文字和它的背景色對比多少、這個按鈕有多大。它看得到結構，算得出靜態的幾何與顏色。這次 axe 漏掉的三條，有一個共同點：都需要**時間或互動**。

```
  axe 看的：一張 DOM 快照                    axe 看不到的：狀態之間的轉換
  ─────────────────────                      ───────────────────────────
  標籤、名稱、角色、標題層級（1.3.1、4.1.2）  視窗縮到 320px 之後的版面（1.4.10）
  文字對比（1.4.3，背景算不出就交給人）       按 Shift+Tab、頁面捲動後焦點在哪（2.4.11）
  目標尺寸（2.5.8，要先打開）                 送出之後焦點有沒有去處（2.4.3）
                                              狀態變化有沒有被唸出來（4.1.3，要報讀軟體）
```

所以三支腳本分工：axe 管快照裡的結構；`contrast.py` 管 CSS 色碼（快照裡算不到的原生元件另外人看）；`keyboard_walk.py` 管按鍵序列與捲動造成的狀態。報讀軟體那一格三支都管不到。對 AI 功能來說，右欄比左欄重要。模型的回應晚幾秒才出現、內容每次不同、可能是追問也可能是錯誤，**整個體驗都發生在狀態轉換裡**。清單上最該驗、這次又沒驗的 4.1.3，就是這個原因：兩個原型每次換畫面都是整塊重畫，`role="status"` 的區塊和文字同時插入頁面；有些報讀軟體只唸既有 live region 的內容變化，同時插入的可能不唸。清單沒有為它改程式：沒有實測證據就改，改完也驗證不了。

## 對比與取捨

| 方法 | 抓得到 | 抓不到 | 這次的成本 |
|---|---|---|---|
| axe 自動掃描 | 結構、名稱、文字對比、目標尺寸（打開後） | 重排、焦點遮擋、焦點去處、報讀 | 25 個畫面一次跑完；版本要釘 |
| 公式算對比（`contrast.py`） | 每組 CSS 色碼，含 hover、焦點外框 | 原生元件內部的顏色；「像不像可以點」 | 色組要人寫，新顏色會被抓 |
| 鍵盤走查（`keyboard_walk.py`） | 陷阱、順序、遮擋、流程走不走得完 | 真實瀏覽器介面、其他瀏覽器、真人習慣 | 每個流程要寫步驟 |
| 報讀軟體（VoiceOver） | 狀態變化唸不唸、雙時區唸出來分不分得清 | — | **未實測** |
| 真人試用 | 看卡片能不能判斷、誤解在哪 | 統計結論（每組 3 人） | **計畫，未執行** |

**為什麼不只跑 axe？** 它最便宜、最好接進 CI，而且這次報了 0 個 WCAG 違規。可是同一份原型有三條 A／AA 不通過，第五節拆掉 A1 時 axe 也照樣是 0。只看 axe 的報告，原型會帶著這三個問題去試用。

**為什麼不直接改 index.html？** 改了最省事，但 Ch 23、Ch 24、Ch 36 的凍結檢查會全部對不上。另存新檔的代價是試用要用哪一份檔案多了一個選擇，計畫第 2 節寫明了。

**為什麼不請 Claude 掃描與修改？** 選修 A 規定不呼叫模型；更根本的理由是這三支腳本是確定性的，重跑會得到同樣的數字，模型的判讀不會。要讓 Claude 參與，合理的位置是讀腳本輸出、提出修改，修改之後仍由腳本重測（示意，本課沒有做）。

## 踩雷集錦

1. **把 axe 的「0 違規」當成「符合 WCAG」**：這次 0 個 WCAG A／AA 違規，量測抓到三條不通過。axe 自己說平均只找得到約 57%。
2. **規則沒跑就宣稱通過**：axe-core 4.14.1 的 `target-size` 預設關閉，不打開時報告裡完全沒有它。報告「0 違規」之前，先確認你在意的那條規則出現在任一欄。
3. **用截圖的視窗大小做鍵盤走查**：900×1100 幾乎不用捲，遮擋看不出來；調矮到 600 才出現。問題要在會發生的條件下量。
4. **修在原檔**：原型被前面幾章的凍結檢查釘了 sha256，直接改會讓三章的驗證一起失效。另存新檔，修前修後才能並排比。
5. **把試用計畫當成試用結果**：計畫寫得越完整，越容易被引用成「試用過了」。紀錄表是空的，就照實寫「計畫，未執行」。
6. **試用版洩漏答案**：切換器列著每一題的原句，原始碼裡有 `role_in_prototype`；P03 的 `reply` 自己招認錯了。受測者看到任何一個，任務 2 就不是盲測。

## 進階：報讀軟體、CI 與沒量的幾條

- **VoiceOver（未實測）。** 清單 A11Y-12 寫了要做的事：在 macOS 打開 VoiceOver、用 Safari 打開兩個 `-a11y` 檔案，走一次 P04 與 K31，記錄每個狀態變化（載入中、提案卡、錯誤、成功）有沒有被唸出來，雙時區兩欄唸出來分不分得清。本課沒有做，所以沒有任何報讀結果可引用；做了之後，把結果填進清單的那一列。
- **接進 CI。** Playwright 官方文件示範了用 axe 掃頁面、只掃 WCAG 標籤、把已知問題列為例外（延伸閱讀第三條）。要接的話，`keyboard_walk.py` 的「全遮 0 次、四條流程走完」也要一起當閘門，不然第五節拆掉 A1 的那種退步不會被擋下。
- **沒量的。** 放大到 200% 文字（1.4.4）、文字間距（1.4.12）、手機觸控與報讀（TalkBack、iOS VoiceOver）、Safari 與 Firefox 的 Tab 行為，清單「沒有做的」一節都列了。320px 的重排涵蓋了一部分放大時的情況，但不等於這兩條；Ch 24 要的 360–430px 版面（雙時區兩欄、確認按鈕在不在第一屏）也沒量，320px 只量了要不要左右捲。
- **錯誤訊息的取捨。** K31 的錯誤畫面只說「找不到符合條件的時段」。照 3.3.3 Error Suggestion，K31 沒過的是 P1（超過 4 小時），只和使用者自己的句子有關，系統知道怎麼改卻沒說；這是 PRD 第 6 節的刻意取捨，[Ch 25](./25-engineering-handoff.md) 交付文件的 HO-Q15 還沒定案，原型不自己改。無障礙清單可以指出衝突，決定要回到 PRD。

## 動手練習

1. **A3 是兩行，哪一行在做事？** 在 `$W/ex/` 的副本裡（檔名以 `index` 開頭），先只拿掉 `.switcher select` 那一行開頭的 `max-width: 100%; `，跑 `axe_scan.py` 看重排那一行；再換一份副本，刪掉 `.switcher .field { min-width: 0; max-width: 100%; }` 那整行。先預測兩次結果。
2. **讓顏色掃描抓到你**：在副本裡把焦點外框色 `#b35900` 全部換成 `#e0a060`，跑 `uv run python scripts/contrast.py <你的副本>`，看結束碼與輸出末段的統計行。為什麼它沒有直接告訴你新外框色的對比？
3. **判斷追問有沒有引導**：「這張卡你會怎麼處理？」「螢幕可以視訊嗎？」「你剛剛停了一下，在想什麼？」「這次比上一題快喔」，哪幾句可以在任務進行中說？對照計畫第 6 節。
4. **寫一張任務卡**：為 P05 之外另一張對的卡（例如 P01）寫任務卡，檢查它有沒有提到人數、設備或房名以外的提示，並寫出「正確行為」與要觀察的欄位。
5. **跑一次 T-5**：找兩位同事，用 `index-a11y.html` 照計畫走一次任務 1（不算樣本），只修任務卡用字。記下你在主持時差點說出口的引導句。

<details>
<summary>練習 1、2 的提示</summary>

練習 1：作者環境下，只拿掉 `select` 的 `max-width` 時，重排仍是「12 個畫面中 0 個要左右捲」；刪掉 `.field` 那一行，回到「12 個畫面中 12 個要左右捲」，axe 違規合計兩次都是 0。真正讓欄位縮進 320px 的是 `.field` 那一行（作者沒有逐一拆開 `min-width` 與 `max-width` 驗證是哪個屬性起作用）。這也是「修了以後要能說出哪一行修的」的例子：差異檔裡兩行都標 A3，只有實驗分得出來。

練習 2：結束碼 1，末段的統計行是「index-ring.html：CSS 色碼 20 個，算過 17 個，排除 2 個，沒涵蓋 1 個：#e0a060」與「23 組；判定 20 組，不通過 0 組；沒涵蓋的色碼 1 個」。腳本不知道新顏色畫在哪個背景上，所以不算比值，只報「有顏色沒算到」；要人把它加進 `PAIRS`（前景、背景、種類）才會算。順帶用第三節的行內腳本算一下 `#e0a060` 對白底：它還過不過非文字的 3？

</details>

## 本章重點整理

- 無障礙清單從「截圖看不出來的」展開，每條寫條號、怎麼測、修前修後；條號對照 W3C 原文，4.1.1 在 2.2 已移除。
- axe 0 個 WCAG A／AA 違規，量測卻抓到三條不通過（1.4.10 重排 727px、2.4.11 焦點全遮 8 次、2.4.3 K31 焦點掉回 body）；axe 看的是快照，漏掉的都需要時間或互動。
- 「0 違規」之前先確認規則有跑：axe-core 4.14.1 的 `target-size` 預設關閉。
- 對比用公式算 CSS 色碼，比值只捨不入；公式答得了「讀不讀得到」，答不了「看不看得出能按」。
- 修在另存檔、重跑三支腳本與原本的功能檢查；拆掉一個修改確認檢查有牙齒，並讀數字（U3 從 6 種變 7 種是量尺誤報）。
- 試用計畫的 AI 特有設定：關掉自己招認錯誤的 reply、用真實延遲、隱藏列出原句的切換器；判讀規則在結果之前寫好。
- 這一輪沒有真人受測者，VoiceOver 未實測；計畫、範本與「未實測」都要照實寫。

## 自我檢核

- [ ] 不看本章，說出 axe 漏掉的三條各是哪個條號、哪支腳本抓到的、修改是哪一行。
- [ ] 「修前 axe 有 25 條違規」和「修前 0 個 WCAG 違規」，哪個對？兩個都對嗎？
- [ ] 為什麼鍵盤走查的視窗是 900×600，而不是截圖的 900×1100？
- [ ] `#767676` 與 `#777777` 在白底上，一個過一個不過；如果比值改成四捨五入，第三節行內腳本的五組裡哪一組的結論會變？
- [ ] 拆掉 A1 之後，哪支腳本會亮紅、哪支不會？這對「只把 axe 接進 CI」代表什麼？
- [ ] 試用計畫為什麼兩組都用 `notes=off`？它讓哪一個問題（Q1～Q3）只能在事後訪談問？
- [ ] 你手上的產品如果要辦第一次試用，哪一個「會讓試用量錯東西」的問題要先修？

## 延伸閱讀

- **[Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/)** — W3C，W3C Recommendation（2024）
  - **讀哪裡**：「New Features in WCAG 2.2」的新增準則清單；Success Criterion 1.4.3、2.4.7、2.4.11、2.5.8、3.3.1、3.3.3、4.1.3
  - **學到什麼**：第一節清單的原文；4.1.3 對應「AI 回應出現時要讓輔助科技讀得到」，3.3.1、3.3.3 對應 K31 的錯誤訊息取捨
  - **前提知識**：HTML 基礎
- **[axe-core](https://github.com/dequelabs/axe-core)** — Deque Systems，GitHub（持續更新）
  - **讀哪裡**：README 的「The Accessibility Rules」、「Getting started」、「Philosophy」
  - **學到什麼**：平均約 57% 的自動化上限、`incomplete` 交給人看的設計；第二節怎麼讀 axe 的報告
  - **前提知識**：讀過上一條
- **[Accessibility testing（Playwright）](https://playwright.dev/docs/accessibility-testing)** — Playwright 官方文件（Microsoft），持續更新
  - **讀哪裡**：「Example accessibility tests」（Scanning an entire page、Scanning for WCAG violations）、「Handling known issues」
  - **學到什麼**：把 axe 掃描寫成測試、只掃 WCAG 標籤、列出已知例外；進階一節接進 CI 的起點
  - **前提知識**：會用 Playwright（[Ch 23](./23-clickable-prototype.md) 第五節）
- **[Don't Make Me Think, rev 4: A Common Sense Approach to UX Research and Design（4th Edition）](https://www.peachpit.com/store/dont-make-me-think-rev-4-a-common-sense-approach-to-9780135958728)** — Steve Krug，New Riders（2026）
  - **讀哪裡**：第 11 章 Usability testing on a dollar a day、第 12 章 DIY Usability Testing、第 13 章 DIY Debriefing: Deciding what to fix（只核對到出版社頁的目錄）
  - **學到什麼**：自己辦一場小型試用、事後決定先修什麼的完整流程；對照第六節的計畫與試用之後的循環
  - **前提知識**：無
- **[Why You Only Need to Test with 5 Users](https://www.nngroup.com/articles/why-you-only-need-to-test-with-5-users/)** — Jakob Nielsen，Nielsen Norman Group（2000）
  - **讀哪裡**：「Iterative Design」、「Why Not Test With a Single User?」、「When To Test More Users」
  - **學到什麼**：多輪小規模試用是用來找問題的；計畫每組 3 人只看方向、要下結論另辦的理由
  - **前提知識**：無

原型的無障礙有了量測，試用有了計畫；可是 PM 平常面對的證據，大多不是一場試用，而是每天累積的產品事件。下一章回到 events.db，先學會讀懂那些數字：事件、session、使用者三種分母，算出來的轉換率會差多少。

→ [Ch 38 — 選修 B：讀懂產品數據](./38-product-data-basics.md)
