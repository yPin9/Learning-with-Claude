// 練習 D 的實作檔。Spec.dfy 由 harness／check.sh 放在旁邊；這個檔案不能重新定義 Sum、Pre、Post。
// 標頭（簽名、requires、ensures）必須保持原樣，check.sh 會逐字比對。
include "Spec.dfy"

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires Pre(total, w)
  ensures Post(total, w, a)
{
  // TODO：實作，加上驗證器需要的迴圈不變式與輔助引理
}
