import { parseDate, parseTime, describeDate } from "./parse.js";
import { explain, TEXT } from "./messages.js";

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
  showError(name, r.error ? explain({ field: name, rule: r.error }) : "");
  if (ECHO[name]) $(`#${name}-help`).textContent = r.value ? ECHO[name](r.value) : HELP[name]; // 把系統的理解說回去
  return r;
}
// 送出失敗：資料一律留在畫面上，焦點移到第一個要改的欄位。
function fail(names) {
  say(TEXT.notYet(names.length));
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
  submit.textContent = on ? TEXT.sending : TEXT.submit;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (sending) return;
  const got = Object.fromEntries(FIELDS.map((n) => [n, check(n)]));
  const bad = FIELDS.filter((n) => got[n].error);
  if (bad.length) return fail(bad);

  const data = Object.fromEntries(FIELDS.map((n) => [n, got[n].value]));
  setSending(true);
  say(TEXT.sending, true);
  let res, body;
  try {
    res = await fetch("/api/bookings", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ ...data, owner: "alice" }) });
    body = await res.json();
  } catch {
    return say(TEXT.unsure);
  } finally {
    setSending(false);
  }
  if (res.ok) {
    const room = form.elements.room.selectedOptions[0].textContent;
    wipe();
    return say(TEXT.booked(room, describeDate(data.date), data.start, data.end), true);
  }
  const field = body.field ?? (body.conflict ? "start" : null); // 衝突沒有欄位，標在開始時間
  if (!field) return say(explain(body));
  showError(field, explain(body));
  fail([field]);
});

function wipe() {
  form.reset();
  for (const n of FIELDS) showError(n, "");
  for (const n in HELP) $(`#${n}-help`).textContent = HELP[n];
  say("");
}
$("#clear").addEventListener("click", wipe);
