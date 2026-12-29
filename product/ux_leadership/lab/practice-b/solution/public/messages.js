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
  unsure: "沒有收到回應，不確定有沒有訂到。資料都還在，請先到「我的預約」確認，再決定要不要重訂。",
  room: (r) => `${r.name}（${r.capacity} 人，${r.equipment.join("、") || "無設備"}）`,
  slot: (r, s) => `${r.name} ${s.start}–${s.end}（${r.capacity} 人，${r.equipment.join("、") || "無設備"}）`,
  free: (w) => `${w.start}–${w.end} 目前是空的。`,
  taken: (name, w) => `${name} ${w.start}–${w.end} 已經有人訂了。`,
  notYours: (name, w) => `${name} ${w.start}–${w.end} 已經有人訂了，你還沒訂到。填的資料都還在。`,
  justTaken: "剛剛被別人訂走了，你還沒訂到。填的資料都還在。",
  own: (name, b) => `${name} 這段時間你已經訂了：「${b.title}」，${b.start}–${b.end}。`,
  roomFull: (name) => `${name} 這一天沒有別的空檔。`,
  choices: (n) => `下面有 ${n} 個可以改訂的時段。`,
  ownChoices: (n) => `要另外再訂，下面有 ${n} 個時段。`,
  dayFull: (date, len) => `${date}，每一間都沒有空檔放得下 ${len}。請換一天，其他資料會保留。`,
  nextDay: (date) => `改看 ${date}`,
  picked: (name, s) => `已改成 ${name} ${s.start}–${s.end}，還沒訂。確認後請按「訂會議室」。`,
  noCheck: "現在查不到哪些時段有空。仍然可以訂，按下「訂會議室」時系統會再確認一次。",
  length: (m) => [m >= 60 && `${Math.floor(m / 60)} 小時`, m % 60 && `${m % 60} 分鐘`].filter(Boolean).join(" "),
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
