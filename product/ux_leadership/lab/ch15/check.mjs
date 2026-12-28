// 來源檢查：不問模型「你確定嗎」，改問「這個值在使用者的句子裡找得到嗎」。純函式，不呼叫任何模型。
const NUM = { 一: 1, 二: 2, 兩: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10, 十一: 11, 十二: 12 };
const TIME = /(\d{1,2}|十[一二]?|[一二兩三四五六七八九])\s*(?:點|[:：]\d{2})/g;
const NEEDS = [[/視訊|連線|線上/, "視訊設備"], [/白板/, "白板"], [/螢幕|投影/, "螢幕"]];
const CITY = /首爾|東京|大阪|紐約|倫敦/;

// 回傳要請使用者多看一眼的地方；空陣列代表每個值都對得回句子
export function toCheck(sentence, out, rooms) {
  const notes = [], room = rooms.find((r) => r.name === out.room), start = Number(out.start.slice(0, 2));
  const said = [...sentence.matchAll(TIME)].map((m) => NUM[m[1]] ?? Number(m[1]));
  if (sentence.includes("中午")) said.push(12);
  if (!said.length) notes.push(`你沒說幾點，${out.start} 是 AI 選的`);
  else if (!said.some((h) => h % 12 === start % 12)) notes.push(`${out.start} 和你說的時間不同`);
  if (!/小時|分鐘|[到–-]\s*(?:下午|晚上|中午)?\s*[\d一二兩三四五六七八九十]/.test(sentence)) notes.push(`你沒說多久，${out.start}–${out.end} 是 AI 預設的`);
  if (out.attendees && !/[\d一二兩三四五六七八九十]\s*(?:個)?(?:人|位)/.test(sentence)) notes.push(`你沒說人數，${out.attendees} 人是 AI 填的`);
  for (const [word, eq] of NEEDS) if (word.test(sentence) && !room.equipment.includes(eq)) notes.push(`${out.room} 沒有${eq}`);
  const named = rooms.find((r) => sentence.includes(r.name));
  if (named && named !== room) notes.push(`你說的是 ${named.name}，這裡換成 ${out.room}`);
  const city = sentence.match(CITY)?.[0];
  if (city) notes.push(`你提到${city}；時間是台北時間，會議室在台北辦公室`);
  return notes;
}
