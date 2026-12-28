// 取消預約：先在畫面上取消，保留 10 秒可以復原，時間到或離開頁面才真的送出 DELETE。
import { explain, TEXT } from "./messages.js";

const HOLD = 10_000, ROUNDS = 6; // 焦點或滑鼠停在「復原」上就再等一輪，最多一分鐘
const $ = (s) => document.querySelector(s);
const rows = $("#rows"), msg = $("#msg");
const waiting = new Map(); // 還能復原的預約：id → 立刻送出的函式
const say = (text, ok = true) => { msg.textContent = text; msg.classList.toggle("ok", ok); };

// 載入中、沒有資料、讀取失敗：三種空白要說三句不同的話。
function showInstead(text, action) {
  $("#list").hidden = Boolean(text);
  $("#empty").hidden = !text;
  const p = document.createElement("p");
  p.textContent = text;
  $("#empty").replaceChildren(p, ...(action ? [action] : []));
}
function bookLink() {
  const a = document.createElement("a");
  a.href = "/book.html";
  a.textContent = TEXT.submit;
  return a;
}
function retryButton() {
  const b = document.createElement("button");
  b.type = "button"; b.className = "btn"; b.textContent = TEXT.reload;
  b.addEventListener("click", load);
  return b;
}
const refresh = () => (rows.children.length ? showInstead("") : showInstead(TEXT.empty, bookLink()));

function draw(b, roomName) {
  const tr = document.createElement("tr");
  for (const t of [b.title, roomName, b.date, `${b.start}-${b.end}`]) tr.insertCell().textContent = t;
  const status = tr.insertCell(), btn = document.createElement("button");
  status.className = "status";
  btn.type = "button";
  btn.className = "btn";
  tr.insertCell().append(btn);
  let timer, rounds;

  const paint = () => {
    const off = waiting.has(b.id);
    tr.classList.toggle("off", off);
    status.textContent = off ? TEXT.cancelled : TEXT.active;
    btn.textContent = off ? TEXT.undo : TEXT.cancel;
    btn.setAttribute("aria-label", `${btn.textContent}：${b.title}`);
  };
  const commit = async () => {
    clearTimeout(timer);
    waiting.delete(b.id);
    btn.disabled = true;
    const res = await fetch(`/api/bookings/${b.id}?user=alice`, { method: "DELETE", keepalive: true }).catch(() => null); // keepalive：頁面關掉也會送完
    if (res?.ok || res?.status === 404) {
      if (tr.contains(document.activeElement)) $("h1").focus();
      tr.remove();
      refresh();
      return say(TEXT.cancelledDone(b.title));
    }
    btn.disabled = false;
    paint();
    say(TEXT.cancelFailed(b.title, res ? explain(await res.json()) : TEXT.offline), false);
  };
  const wait = () => { timer = setTimeout(() => (--rounds > 0 && btn.matches(":focus-visible, :hover") ? wait() : commit()), HOLD); };

  btn.addEventListener("click", () => {
    if (waiting.has(b.id)) {
      clearTimeout(timer);
      waiting.delete(b.id);
      say(TEXT.restored(b.title));
    } else {
      waiting.set(b.id, commit);
      rounds = ROUNDS;
      wait();
      say(TEXT.cancelledNow(b.title));
    }
    paint();
  });
  paint();
  return tr;
}

async function load() {
  showInstead(TEXT.loading);
  const get = async (path) => { const r = await fetch(path); if (!r.ok) throw new Error(r.status); return r.json(); };
  try {
    const [list, rooms] = await Promise.all([get("/api/bookings?owner=alice"), get("/api/rooms")]);
    rows.replaceChildren(...list.map((b) => draw(b, rooms.find((r) => r.id === b.room)?.name ?? b.room)));
    refresh();
  } catch {
    showInstead(TEXT.loadFailed, retryButton());
  }
}
addEventListener("pagehide", () => { for (const commit of [...waiting.values()]) commit(); });
addEventListener("pageshow", (e) => { if (e.persisted) load(); });
load();
