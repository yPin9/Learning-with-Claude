// 使用者寫的日期與時間 → 後端要的格式。純函式，瀏覽器與 Node 都能用。
// 原則：寫法從寬，意思不猜。看不出唯一的意思就回傳 error，讓畫面去問。
const pad = (n) => String(n).padStart(2, "0");
const clean = (s) => s.normalize("NFKC").trim().replace(/\s+/g, " "); // 全形數字與標點 → 半形
const WEEK = "日一二三四五六";

function real(y, m, d) { // 2 月 30 日這種不存在的日期，Date 會默默進位，所以要轉回來比對
  const t = new Date(Date.UTC(y, m - 1, d));
  return t.getUTCMonth() === m - 1 && t.getUTCDate() === d ? { value: `${y}-${pad(m)}-${pad(d)}` } : { error: "no-such-day" };
}

// now 是 "2026-12-02T14:05" 這種字串
export function parseDate(text, now) {
  const s = clean(text), today = now.slice(0, 10);
  const word = ["今天", "明天", "後天"].indexOf(s);
  if (word >= 0) return { value: new Date(Date.parse(today) + word * 864e5).toISOString().slice(0, 10) };
  let m;
  if ((m = s.match(/^(\d{4})(\d{2})(\d{2})$/))) return real(+m[1], +m[2], +m[3]);
  if ((m = s.match(/^(\d{3,4}) ?[-/.年] ?(\d{1,2}) ?[-/.月] ?(\d{1,2}) ?日?$/)))
    return real(+m[1] + (m[1].length === 3 ? 1911 : 0), +m[2], +m[3]); // 三位數年份是民國年
  if ((m = s.match(/^(\d{1,2}) ?[-/.月] ?(\d{1,2}) ?日?$/))) { // 沒寫年份：取今天以後最近的那一天
    const y = +today.slice(0, 4), a = real(y, +m[1], +m[2]);
    return a.value >= today ? a : real(y + 1, +m[1], +m[2]);
  }
  return { error: "format" };
}

export function parseTime(text) {
  const s = clean(text).toLowerCase().replaceAll(" ", "");
  const m = s.match(/^(上午|早上|中午|下午|晚上)?(\d{1,2})(?:[:點](\d{2}|半)?分?)?(am|pm)?$/) ?? s.match(/^()(\d{1,2})(\d{2})$/);
  if (!m) return { error: "format" };
  let h = +m[2];
  const min = m[3] === "半" ? 30 : +(m[3] ?? 0);
  const pm = /下午|晚上/.test(m[1] ?? "") || m[4] === "pm", am = /上午|早上/.test(m[1] ?? "") || m[4] === "am";
  if (pm && h < 12) h += 12;
  if (am && h === 12) h = 0;
  return h > 23 || min > 59 ? { error: "format" } : { value: `${pad(h)}:${pad(min)}` };
}

export function describeDate(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return `${y} 年 ${m} 月 ${d} 日，週${WEEK[new Date(iso).getUTCDay()]}`;
}
