// 後端的拒絕 → 使用者看得懂的一句話，以及該去改哪一欄。沒有匯入 React，可以在 Node 裡逐條測。
import { CLOSE, OPEN, toMinutes, type ApiError, type BookingDraft } from "../../shared/domain.ts";

export type FieldId = "room" | "title" | "start" | "end";
export type Problem = { field: FieldId | null; text: string };

export function explain({ code, field, rule, conflict }: ApiError, sent: BookingDraft): Problem {
  if (code === "E-4090" && conflict) return { field: "start", text: `${conflict.start}–${conflict.end} 已經有人訂了，請換時段或會議室。` };
  if (code === "E-4012") switch (rule) {
    case "room": return { field: "room", text: "請選一間會議室。" };
    case "required": return { field: "title", text: "請寫主旨，別人才知道這個時段在做什麼。" };
    case "past": return { field: "start", text: "這個時間已經過了，請選晚一點的時段，或換一天。" };
    case "R2": return { field: "end", text: "結束時間要晚於開始時間。" };
    case "P1": return { field: "end", text: "一次最長 4 小時，更長的會議請分成兩筆。" };
    // 後端一律說是 start 的錯。開始在開放時間內的話，要改的其實是結束。
    case "R3": return toMinutes(sent.start) >= OPEN && toMinutes(sent.start) < CLOSE
      ? { field: "end", text: "會議室只開放到 20:00，請提早結束。" }
      : { field: "start", text: "會議室開放時間是 08:00 到 20:00。" };
    case "format":
      if (field === "start" || field === "end") return { field, text: `請選${field === "start" ? "開始" : "結束"}時間。` };
  }
  if (!/^E-4\d{3}$/.test(code)) return OFFLINE; // 閘道或伺服器自己壞了。它可能已經訂好才壞掉，所以不能說「沒有接受」
  // 走到這裡的不是使用者改得了的。說清楚沒訂成、內容還在，並留下代碼給支援的人查。
  return { field: null, text: `系統沒有接受這筆預約，內容都還在。請聯絡行政，並附上代碼 ${code}${field ? `（${field}）` : ""}。` };
}

export const OFFLINE: Problem = { field: null, text: "沒有收到明確的答覆，不確定有沒有訂到。內容都還在，再按一次送出就好，不會重複訂。" };
