// 第一版切片：只換掉這個檔案，加上 r1.mjs 裡兩處 HTML 取代。表單仍是 11 欄，後端一行都沒改。
const $ = (s) => document.querySelector(s);
const form = $("#f"), msg = $("#msg"), submit = $("#submit");
const NAME = { room: "會議室", title: "主旨", date: "日期", start: "起始時間", end: "結束時間", attendees: "人數", dept: "部門代碼", ext: "分機", cost: "成本中心", purpose: "用途說明" };
const HOW = { format: "的格式看不懂，日期請寫 2026/12/07，時間請寫 10:00", past: "已經過了", R2: "要晚於開始", R3: "超出 08:00 到 20:00", P1: "超過單筆 4 小時的上限" };
let sending = false;

const say = (text, field) => { msg.textContent = text; if (field) form.elements[field].focus(); };
const busy = (on) => { sending = on; submit.setAttribute("aria-disabled", String(on)); submit.textContent = on ? "送出中…" : "送出"; };
$("#clear").addEventListener("click", () => { form.reset(); say(""); });

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (sending) return;
  const v = Object.fromEntries(new FormData(form));
  const missing = Object.keys(NAME).filter((k) => !v[k]);
  if (missing.length) return say(`還沒訂到：${missing.map((k) => NAME[k]).join("、")}沒有填。`, missing[0]);
  busy(true); say("");
  let res, body;
  try {
    res = await fetch("/api/bookings", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ ...v, date: v.date.replaceAll("/", "-"), owner: "alice" }) });
    body = await res.json();
  } catch {
    return say("不確定有沒有訂到。請先到「我的預約」確認，不要直接重送。");
  } finally { busy(false); }
  const roomName = form.elements.room.selectedOptions[0].dataset.name;
  if (res.ok) { form.reset(); return say(`訂到了：${roomName}，${v.date} ${body.start}–${body.end}，${body.title}`); }
  if (body.conflict) return say(`還沒訂到：${roomName} ${body.conflict.start}–${body.conflict.end} 已經有人訂。換時間或房間即可，其他欄都還在。`, "start");
  say(`還沒訂到：${NAME[body.field] ?? "這筆資料"}${HOW[body.rule] ?? "有問題"}。`, body.field);
});
