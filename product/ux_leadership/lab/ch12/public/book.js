import { parseDate, parseTime, describeDate } from "./parse.js";
import { fieldMessage, conflictMessage } from "./messages.js";

const $ = (s) => document.querySelector(s);
const form = $("#f"), msg = $("#msg"), submit = $("#submit");
const FIELDS = ["room", "title", "date", "start", "end"];
const keep = (t) => ({ value: t });
const PARSE = { room: keep, title: keep, date: (t) => parseDate(t, now), start: parseTime, end: parseTime };
const ECHO = { date: describeDate, start: (v) => v, end: (v) => v };
const HELP = Object.fromEntries(Object.keys(ECHO).map((n) => [n, $(`#${n}-help`).textContent]));
let now = new Date().toISOString().slice(0, 16), sending = false;
fetch("/api/now").then((r) => r.json()).then((r) => { now = r.now; }).catch(() => {});

const read = (name) => { const t = form.elements[name].value.trim(); return t ? PARSE[name](t) : { error: "required" }; };
const say = (text, ok = false) => { msg.textContent = text; msg.classList.toggle("ok", ok); };
function showError(name, text) {
  form.elements[name].setAttribute("aria-invalid", String(Boolean(text)));
  $(`#${name}-err`).textContent = text;
}
function check(name) {
  const r = read(name);
  showError(name, r.error ? fieldMessage(name, r.error) : "");
  if (ECHO[name]) $(`#${name}-help`).textContent = r.value ? ECHO[name](r.value) : HELP[name]; // 把系統的理解說回去
  return r;
}
// 送出失敗：資料一律留在畫面上，焦點移到第一個要改的欄位。
function fail(names) {
  say(`還沒訂到，有 ${names.length} 欄要改。其他資料都還在。`);
  form.elements[names[0]].focus();
}

// 離開欄位、而且有填東西，才檢查；空白的留到送出時再說。
form.addEventListener("change", (e) => { if (e.target.value.trim()) check(e.target.name); });
// 已經標成錯的欄位，一改對就立刻解除。
form.addEventListener("input", (e) => {
  if (e.target.getAttribute("aria-invalid") === "true" && !read(e.target.name).error) check(e.target.name);
});

function setSending(on) {
  sending = on;
  submit.setAttribute("aria-disabled", String(on)); // 不用 disabled，否則焦點會掉
  submit.textContent = on ? "送出中…" : "送出";
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (sending) return;
  const got = Object.fromEntries(FIELDS.map((n) => [n, check(n)]));
  const bad = FIELDS.filter((n) => got[n].error);
  if (bad.length) return fail(bad);

  const data = Object.fromEntries(FIELDS.map((n) => [n, got[n].value]));
  setSending(true);
  say("送出中…", true);
  let res, body;
  try {
    res = await fetch("/api/bookings", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ ...data, owner: "alice" }) });
    body = await res.json();
  } catch {
    return say("沒有收到回應，不確定有沒有訂到。資料都還在，請先到「個人單據」確認，再決定要不要重送。");
  } finally {
    setSending(false);
  }
  if (res.ok) {
    const room = form.elements.room.selectedOptions[0].textContent;
    wipe();
    return say(`已訂好 ${room}，${describeDate(data.date)} ${data.start}–${data.end}。`, true);
  }
  const field = body.rule === "R1" ? "start" : body.field;
  if (!field) return say("沒有訂到，系統出了問題。資料都還在，請稍後再送一次。");
  showError(field, body.rule === "R1" ? conflictMessage(body.conflict) : fieldMessage(field, body.rule));
  fail([field]);
});

function wipe() {
  form.reset();
  for (const n of FIELDS) showError(n, "");
  for (const n in HELP) $(`#${n}-help`).textContent = HELP[n];
  say("");
}
$("#clear").addEventListener("click", wipe);
