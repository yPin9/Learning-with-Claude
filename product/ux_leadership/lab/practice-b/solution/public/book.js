import { parseDate, parseTime, describeDate } from "./parse.js";
import { explain, TEXT } from "./messages.js";
import { lookup, ownBooking, same } from "./slots.js";

const $ = (s) => document.querySelector(s);
const form = $("#f"), msg = $("#msg"), submit = $("#submit"), slots = $("#slots");
const FIELDS = ["room", "title", "date", "start", "end"];
const WHEN = ["room", "date", "start", "end"]; // 有沒有空，只和這四欄有關
const keep = (t) => ({ value: t });
const PARSE = { room: keep, title: keep, date: (t) => parseDate(t, now), start: parseTime, end: parseTime };
const ECHO = { date: describeDate, start: (v) => v, end: (v) => v };
const HELP = Object.fromEntries(Object.keys(ECHO).map((n) => [n, $(`#${n}-help`).textContent]));
let now = new Date().toISOString().slice(0, 16), sending = false;
fetch("/api/now").then((r) => r.json()).then((r) => { now = r.now; }).catch(() => {});

// 會議室選單：容量與設備來自後端。讀不到時，HTML 裡的房名還在，照樣可以選。
let rooms = [];
fetch("/api/rooms").then((r) => r.json()).then((list) => {
  rooms = list;
  for (const r of rooms) {
    const o = [...form.elements.room.options].find((x) => x.value === r.id) ?? form.elements.room.appendChild(new Option("", r.id));
    o.textContent = TEXT.room(r); // 改字就好，不重建選單，已經選到的不會跑掉
  }
}).catch(() => {});
const nameOf = (id) => rooms.find((r) => r.id === id)?.name ?? form.elements.room.querySelector(`[value="${id}"]`)?.textContent ?? id;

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
form.addEventListener("change", (e) => {
  if (e.target.value.trim()) check(e.target.name);
  if (WHEN.includes(e.target.name)) precheck();
});
// 已經標成錯的欄位，一改對就立刻解除。
form.addEventListener("input", (e) => {
  if (e.target.getAttribute("aria-invalid") === "true" && !read(e.target.name).error) check(e.target.name);
});

// ── 替代時段 ──────────────────────────────────────────
let asking = 0; // 每問一次加一，回來時號碼不同就是過期的答案
let sawFree = ""; // 畫面上說過「空的」是哪一個時段；沒說過，就不能怪「剛剛被訂走」
const key = (w) => [w.room, w.date, w.start, w.end].join();
function closeSlots() {
  if (msg.dataset.about === "slots") { say(""); delete msg.dataset.about; }
  slots.hidden = true;
  slots.replaceChildren();
}
function note(text, ok) { say(text, ok); msg.dataset.about = "slots"; }

// 四欄都看得懂就先查一次。只提醒，不擋送出：查完到送出之間，情況還會變。
async function precheck() {
  const id = ++asking;
  closeSlots();
  const got = WHEN.map((n) => [n, read(n)]);
  if (sending || got.some(([, r]) => r.error)) return;
  for (const [n] of got) showError(n, ""); // 上一次查詢留下的規則錯誤先清掉
  const want = Object.fromEntries(got.map(([n, r]) => [n, r.value]));
  const r = await lookup(want, now).catch(() => null);
  const own = r?.list && !same(r.list[0], want) ? await ownBooking(want).catch(() => null) : null;
  if (id !== asking) return;
  if (!r) return note(TEXT.noCheck);
  if (r.error) return showError(r.error.field, explain(r.error));
  if (same(r.list[0], want)) { sawFree = key(want); return note(TEXT.free(want), true); }
  offer(want, r.list, own, TEXT.taken(nameOf(want.room), want));
}

function button(text, onClick) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "btn"; b.textContent = text;
  b.addEventListener("click", onClick);
  return b;
}
function offer(want, list, own, lead) {
  const name = nameOf(want.room), n = list.length;
  const [h, m, h2, m2] = `${want.start}:${want.end}`.split(":").map(Number);
  const rest = !n ? TEXT.dayFull(describeDate(want.date), TEXT.length(h2 * 60 + m2 - h * 60 - m))
    : (list.some((s) => s.room === want.room) || own ? "" : TEXT.roomFull(name)) + (own ? TEXT.ownChoices(n) : TEXT.choices(n));
  note((own ? TEXT.own(name, own) : lead) + rest);
  slots.replaceChildren(...(n ? list.map((s) => button(TEXT.slot(rooms.find((r) => r.id === s.room) ?? { name: s.room, capacity: "？", equipment: [] }, s), () => pick(s, want.date))) : [nextDay(want.date)]));
  slots.hidden = false;
}
function set(values) { // 只換這幾欄，主旨不動
  for (const [n, v] of Object.entries(values)) { form.elements[n].value = v; check(n); }
}
function pick(s, date) {
  if (sending) return;
  asking++;
  sawFree = key({ ...s, date });
  set({ ...s, date });
  closeSlots();
  note(TEXT.picked(nameOf(s.room), s), true);
  submit.focus(); // 被按的按鈕消失了，焦點要有地方去
}
function nextDay(date) {
  const next = new Date(Date.parse(date) + 864e5).toISOString().slice(0, 10);
  return button(TEXT.nextDay(describeDate(next)), async () => {
    set({ date: next });
    slots.focus();
    await precheck();
    (slots.hidden ? submit : slots).focus();
  });
}

// ── 送出 ──────────────────────────────────────────────
function setSending(on) {
  sending = on;
  submit.setAttribute("aria-disabled", String(on)); // 不用 disabled，否則焦點會掉
  submit.textContent = on ? TEXT.sending : TEXT.submit;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (sending) return;
  asking++; // 還在路上的預先檢查作廢，以這次送出的結果為準
  closeSlots();
  const got = Object.fromEntries(FIELDS.map((n) => [n, check(n)]));
  const bad = FIELDS.filter((n) => got[n].error);
  if (bad.length) return fail(bad);

  const data = Object.fromEntries(FIELDS.map((n) => [n, got[n].value]));
  setSending(true);
  say(TEXT.sending, true);
  let res, body, list, own;
  try {
    res = await fetch("/api/bookings", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ ...data, owner: "alice" }) });
    body = await res.json();
    if (res.status === 409) [list, own] = await Promise.all([ // 查不到就算了，退回一般的錯誤訊息
      body.alternatives ?? lookup(data, now).then((r) => r.list, () => null), ownBooking(data).catch(() => null)]);
  } catch {
    return say(TEXT.unsure);
  } finally {
    setSending(false);
  }
  if (res.ok) {
    wipe();
    return say(TEXT.booked(nameOf(data.room), describeDate(data.date), data.start, data.end), true);
  }
  if (list) {
    offer(data, list, own, sawFree === key(data) ? TEXT.justTaken : TEXT.notYours(nameOf(data.room), data));
    return slots.focus(); // 停在群組上：聽得到訊息，連按兩下 Enter 也不會誤選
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
}
