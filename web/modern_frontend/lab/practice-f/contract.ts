// 練習的約定：檢查器扮演資料庫，你交出一個能處理請求的網站。
import type { Booking, Room } from "../shared/domain.ts";
import type { Options } from "../server/api.ts";

/** 會議室資料。directions、mapUrl、note 是行政同事在後台填的，填什麼都有可能。 */
export type RoomInfo = Room & { directions: string; mapUrl: string; note: string };
/** 資料庫給的完整資料。預約裡有主旨與人名，公開頁不能外流。 */
export type Input = { now: string; rooms: RoomInfo[]; bookings: Booking[] };

export type Context = {
  /** 每個請求呼叫一次。可能要等，也可能丟出例外。 */
  load: () => Promise<Input>;
  /** development：瀏覽器端要打包成開發版，水合不一致才會有警告。 */
  mode: "production" | "development";
};
export type Site = {
  /** 處理 GET /rooms，回傳 true；其他網址回傳 false，就會去 publicDir 找檔案。 */
  handler: NonNullable<Options["handler"]>;
  publicDir: string;
};
/** 你的 site.ts 要匯出名字叫 open 的這個函式。 */
export type Open = (context: Context) => Promise<Site>;
