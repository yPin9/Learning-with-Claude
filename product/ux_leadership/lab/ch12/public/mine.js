// 取消預約：先在畫面上取消，保留 10 秒可以復原，時間到或離開頁面才真的送出 DELETE。
const HOLD = 10_000, ROUNDS = 6; // 焦點或滑鼠停在「復原」上就再等一輪，最多一分鐘
const rows = document.querySelector("#rows"), msg = document.querySelector("#msg");
const waiting = new Map(); // 還能復原的預約：id → 立刻送出的函式
const say = (text, ok = true) => { msg.textContent = text; msg.classList.toggle("ok", ok); };

function draw(b) {
  const tr = document.createElement("tr");
  for (const t of [b.title, b.room, b.date, `${b.start}-${b.end}`]) tr.insertCell().textContent = t;
  const status = tr.insertCell(), btn = document.createElement("button");
  status.className = "status";
  btn.type = "button";
  btn.className = "btn";
  tr.insertCell().append(btn);
  let timer, rounds;

  const paint = () => {
    const off = waiting.has(b.id);
    tr.classList.toggle("off", off);
    status.textContent = off ? "已取消" : "已登記";
    btn.textContent = off ? "復原" : "取消預約";
    btn.setAttribute("aria-label", `${btn.textContent}：${b.title}`);
  };
  const commit = async () => {
    clearTimeout(timer);
    waiting.delete(b.id);
    btn.disabled = true;
    const res = await fetch(`/api/bookings/${b.id}?user=alice`, { method: "DELETE", keepalive: true }).catch(() => null); // keepalive：頁面關掉也會送完
    if (res?.ok || res?.status === 404) {
      if (tr.contains(document.activeElement)) document.querySelector("h1").focus();
      tr.remove();
      return say(`「${b.title}」已經取消。`);
    }
    btn.disabled = false;
    paint();
    say(`「${b.title}」沒有取消成功，預約還在。請再試一次。`, false);
  };
  const wait = () => { timer = setTimeout(() => (--rounds > 0 && btn.matches(":focus-visible, :hover") ? wait() : commit()), HOLD); };

  btn.addEventListener("click", () => {
    if (waiting.has(b.id)) {
      clearTimeout(timer);
      waiting.delete(b.id);
      say(`「${b.title}」已復原，預約沒有變動。`);
    } else {
      waiting.set(b.id, commit);
      rounds = ROUNDS;
      wait();
      say(`「${b.title}」已取消，可以按「復原」救回來。`);
    }
    paint();
  });
  paint();
  return tr;
}

async function load() {
  const list = await (await fetch("/api/bookings?owner=alice")).json();
  rows.replaceChildren(...list.map(draw));
}
addEventListener("pagehide", () => { for (const commit of [...waiting.values()]) commit(); });
addEventListener("pageshow", (e) => { if (e.persisted) load(); });
load();
