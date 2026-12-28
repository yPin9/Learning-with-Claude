// 後端的 {field, rule} → 使用者看得懂的話。文字集中在這裡，Ch 13 會整份重寫。
const TEXT = {
  "room.required": "請選一間會議室。",
  "title.required": "請填主旨。",
  "date.required": "請填日期。",
  "start.required": "請填開始時間。",
  "end.required": "請填結束時間。",
  "date.format": "看不懂這個日期。可以寫 2026-12-17、12/17 或「明天」。",
  "date.no-such-day": "這個月沒有這一天，請檢查日期。",
  "start.format": "看不懂這個時間。可以寫 10:00 或「下午 2 點」。",
  "end.format": "看不懂這個時間。可以寫 11:00 或「下午 3 點」。",
  "start.past": "這個時間已經過了，請檢查日期和時間。",
  "start.R3": "會議室只開放 08:00 到 20:00。如果是下午 2 點，請寫 14:00 或「下午 2 點」。",
  "end.R2": "結束時間要比開始時間晚。",
  "end.P1": "一次最長 4 小時，請縮短或分成兩筆。",
};
export const fieldMessage = (field, rule) => TEXT[`${field}.${rule}`] ?? "這一欄有問題，請檢查後再送出。";
export const conflictMessage = ({ start, end }) => `${start}–${end} 已經有人訂了，請改時間或換一間會議室。`;
