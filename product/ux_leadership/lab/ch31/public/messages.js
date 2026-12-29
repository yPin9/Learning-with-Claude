// 所有會顯示給使用者的句子都在這裡。鍵值來自後端合約：code，或 code.field.rule。
// what＝發生什麼（必要時含原因），fix＝現在可以怎麼做。兩個都要有。
const ERRORS = {
  "room.required": { what: "還沒選會議室。", fix: "請選一間。" },
  "title.required": { what: "還沒填主旨。", fix: "寫一句同事看得懂的話，例如「週會」。" },
  "date.required": { what: "還沒填日期。", fix: "例如 12/17 或「明天」。" },
  "start.required": { what: "還沒填開始時間。", fix: "例如 10:00。" },
  "end.required": { what: "還沒填結束時間。", fix: "例如 11:00。" },
  "date.format": { what: "看不懂這個日期。", fix: "可以寫 2026-12-17、12/17 或「明天」。" },
  "date.no-such-day": { what: "這個月沒有這一天。", fix: "請檢查日期。" },
  "start.format": { what: "看不懂這個時間。", fix: "可以寫 10:00 或「下午 2 點」。" },
  "end.format": { what: "看不懂這個時間。", fix: "可以寫 11:00 或「下午 3 點」。" },
  "room.room": { what: "這間會議室已經不開放預約。", fix: "請選另一間。" },
  "start.past": { what: "這個時間已經過了。", fix: "請檢查日期和時間。" },
  "start.R3": { what: "會議室只開放 08:00 到 20:00。", fix: "如果是下午 2 點，請寫 14:00 或「下午 2 點」。" },
  "end.R2": { what: "結束時間沒有晚於開始時間。", fix: "請改其中一個。" },
  "end.P1": { what: "一次最長 4 小時。", fix: "請縮短，或分成兩筆預約。" },
  "E-4090": { what: ({ conflict: c }) => `${c.start}–${c.end} 已經有人訂了。`, fix: "請改時間，或換一間會議室。" },
  "E-4030": { what: "這筆預約是別人訂的，只有預約人能取消。", fix: "請聯絡預約人。" },
  "E-4040": { what: "找不到這筆預約，可能已經取消了。", fix: "請重新整理，看最新的清單。" },
  "E-4000": { what: "系統讀不懂送出的內容，這不是你的問題。", fix: "請重新整理後再試一次；還是不行，請把代碼 E-4000 告訴客服。" },
};
const UNKNOWN = { what: "系統出了問題，這次沒有成功。", fix: "請稍後再試一次。" };

export function lookup(body) {
  const hit = ERRORS[`${body.field}.${body.rule}`] ?? ERRORS[body.code];
  const { what, fix } = hit ?? UNKNOWN;
  return { known: Boolean(hit), what: typeof what === "function" ? what(body) : what, fix };
}
export const explain = (body) => { const m = lookup(body); return `${m.what}${m.fix}`; };

export const TEXT = {
  submit: "訂會議室", sending: "正在訂…",
  notYet: (n) => `還沒訂到，有 ${n} 欄要改。其他資料都還在。`,
  booked: (room, date, start, end) => `訂好了：${room}，${date} ${start}–${end}。`,
  checking: "連線不穩，正在確認有沒有訂到…",
  unsure: "還沒有收到回應，不確定有沒有訂到。請再按一次「訂會議室」確認，不會重複訂。",
  stale: "上次送出後一直沒有收到回應。資料放回來了，還要訂的話請再按一次「訂會議室」，不會重複訂。",
  active: "已預約", cancelled: "已取消", cancel: "取消預約", undo: "復原",
  cancelledNow: (t) => `「${t}」已取消，可以按「復原」救回來。`,
  restored: (t) => `「${t}」已復原，預約沒有變動。`,
  cancelledDone: (t) => `「${t}」已經取消。`,
  cancelFailed: (t, why) => `「${t}」沒有取消成功，預約還在。${why}`,
  offline: "連不上網路，請恢復連線後再試一次。",
  loading: "正在讀取你的預約…",
  empty: "你目前沒有預約。訂好的會議室會出現在這裡。",
  loadFailed: "現在讀不到你的預約。已經訂好的不會受影響。", reload: "重新讀取",
};
