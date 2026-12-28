// 和 ch13 的 book.js 相同，加上：冪等鍵、自動重試、重新整理後接續（Ch 31）。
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
  const old = pending.get();
  // 同一個意圖用同一個鍵；內容改了，就是新的意圖。
  const job = old && JSON.stringify(old.data) === JSON.stringify(data) ? old : { key: crypto.randomUUID(), data };
  await finish({ ...job, at: Date.now() });
});

// 還沒得到答案的那一次送出。sessionStorage 重新整理後還在，關掉分頁就沒了。
const pending = {
  get: () => JSON.parse(sessionStorage.getItem("booking-pending")),
  set: (job) => sessionStorage.setItem("booking-pending", JSON.stringify(job)),
  clear: () => sessionStorage.removeItem("booking-pending"),
};
const FRESH = 2 * 60_000; // 超過兩分鐘就不自動重送，先問使用者（作者暫定的數字）
const WAITS = [0, 500, 1500, 3000]; // 第一次立刻送，之後間隔拉長，並加一點隨機
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// 送到有明確答案為止；全部失敗就回傳 null，代表「不知道」。
async function ask(job) {
  for (const wait of WAITS) {
    if (wait) { say(TEXT.checking, true); await sleep(wait * (1 + Math.random() * 0.2)); }
    try {
      const res = await fetch("/api/bookings", {
        method: "POST",
        headers: { "content-type": "application/json", "idempotency-key": `"${job.key}"` },
        body: JSON.stringify({ ...job.data, owner: "alice" }),
        signal: AbortSignal.timeout(8000),
      });
      const body = await res.json();
      if (res.status >= 500 || body.code === "E-4091") continue; // 伺服器出錯，或同一筆還在處理
      return { ok: res.ok, body };
    } catch { /* 斷線或逾時：不知道結果，用同一個鍵再問一次 */ }
  }
  return null;
}

async function finish(job) {
  pending.set(job);
  setSending(true);
  say(TEXT.sending, true);
  const answer = await ask(job);
  setSending(false);
  if (!answer) return say(TEXT.unsure);
  pending.clear();
  const { data } = job, { ok, body } = answer;
  if (ok) {
    const room = [...form.elements.room.options].find((o) => o.value === data.room).textContent; // 用送出去的那份，等待中使用者可能改了選單
    wipe();
    return say(TEXT.booked(room, describeDate(data.date), data.start, data.end), true);
  }
  const field = body.field ?? (body.conflict ? "start" : null); // 衝突沒有欄位，標在開始時間
  if (!field) return say(explain(body));
  showError(field, explain(body));
  fail([field]);
}

// 重新整理，或網路恢復：把上次的內容放回來。夠新就接著問，太久就讓使用者決定。
function resume() {
  const job = pending.get();
  if (!job || sending) return;
  for (const n of FIELDS) form.elements[n].value = job.data[n];
  if (Date.now() - job.at < FRESH) finish(job); else say(TEXT.stale);
}
addEventListener("online", resume);
resume();

function wipe() {
  form.reset();
  for (const n of FIELDS) showError(n, "");
  for (const n in HELP) $(`#${n}-help`).textContent = HELP[n];
  say("");
}
$("#clear").addEventListener("click", wipe);
