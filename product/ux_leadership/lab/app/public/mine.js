const rows = document.querySelector("#rows");
async function load() {
  const list = await (await fetch("/api/bookings?owner=alice")).json();
  rows.replaceChildren(...list.map((b) => {
    const tr = document.createElement("tr");
    for (const t of [b.title, b.room, b.date, `${b.start}-${b.end}`]) tr.insertCell().textContent = t;
    const s = tr.insertCell();
    s.className = "status";
    s.textContent = "已登記";
    const act = tr.insertCell();
    for (const [icon, fn] of [["✎", () => { location.href = "/book.html"; }], ["✕", () => remove(b.id)]]) {
      const btn = document.createElement("button");
      btn.className = "icon";
      btn.textContent = icon;
      btn.addEventListener("click", fn);
      act.append(btn);
    }
    return tr;
  }));
}
async function remove(id) {
  await fetch(`/api/bookings/${id}?user=alice`, { method: "DELETE" });
  load();
}
load();
