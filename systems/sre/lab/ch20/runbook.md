# 手冊：開賣時座位服務塞住（降入口、清隊伍）

負責人：立安　　上次照做：2027-03-24（冠宇，測試環境，9 分鐘）

## 什麼時候用
三件事同時成立才用。少一件，就不是這本手冊，直接看「升級給誰」。
- 送出訂單的成功率低於 50%
- 座位服務的隊伍超過 800 筆（做完時對方已經逾時）
- 正在大型開賣，或剛開賣一小時內

做了會怎樣：九成的人會停在排隊頁，隊伍裡的請求會被丟掉。使用者看到的是「請重新選位」。
你有權直接做步驟 1、2。步驟 4 要先看步驟 3 的結果。

## 先確認
```sh
curl -sS "$OPS/status"
```
```expect
success<50
queue>800
```
不一樣時：`success` 正常就停下來，不要動。`queue` 很小但成功率很低，是別的問題，叫二線。

## 步驟 1：留下現場
```sh
curl -sS "$OPS/status" -o before.txt -w "saved=%{size_download}\n"
```
```expect
saved>0
```
不一樣時：存不了就截圖，繼續做步驟 2。不要為了證據停在這裡。

## 步驟 2：把入口降到 10%
```sh
curl -sS -X POST "$OPS/release?percent=10"
curl -sS "$OPS/status"
```
```expect
release=10
```
不一樣時：`release` 沒有變成 10，代表指令沒有生效，就算它回 ok。停下來，叫二線從候位室後台改。

## 步驟 3：隊伍裡有沒有已經扣款的訂單
```sh
curl -sS "$OPS/queue"
```
```expect
paid=0
```
不一樣時：**停。不要做步驟 4。** 打給佩珊，要一個人同意才能清。等的時候入口維持 10%。

## 步驟 4：清空隊伍，等成功率回來
```sh
curl -sS -X POST "$OPS/queue/clear"
curl -sS "$OPS/status"
```
```expect wait=4
success>=95
queue<=800
```
不一樣時：看四次還沒回來，代表座位服務自己有別的問題。入口維持 10%，叫二線。

## 步驟 5：放到 30%
```sh
curl -sS -X POST "$OPS/release?percent=30"
curl -sS "$OPS/status"
```
```expect hold=3
release=30
success>=95
queue<=800
```
不一樣時：回到步驟 2，然後叫二線。不要試第二次。

## 步驟 6：放到 60%
```sh
curl -sS -X POST "$OPS/release?percent=60"
curl -sS "$OPS/status"
```
```expect hold=3
release=60
success>=95
queue<=800
```
不一樣時：回到步驟 2，然後叫二線。

## 步驟 7：全部放行
```sh
curl -sS -X POST "$OPS/release?percent=100"
curl -sS "$OPS/status"
```
```expect hold=3
release=100
success>=95
queue<=800
```
不一樣時：回到步驟 6 的 60%，維持到開賣結束。

## 停止條件
- 任何一步的結果和「預期看到」不同，而「不一樣時」沒有寫到你看到的情況
- 同一個步驟做了兩次還是不對
- 開始做之後 15 分鐘，成功率還沒有回到 95%

## 升級給誰
- 二線：看值班表。5 分鐘沒有回應，打下一位
- 已扣款的訂單：佩珊。沒有回應，找思妤
- 已經超過 3 分鐘成功率低於 90%：宣告事故，不用先問

## 什麼時候可以丟掉這本
重試預算與隊伍上限都上線，而且壓測裡座位服務變慢之後會自己恢復。目標日 2027-04-19，負責人冠宇。到時沒有完成，這本繼續有效，重新照做一次。
