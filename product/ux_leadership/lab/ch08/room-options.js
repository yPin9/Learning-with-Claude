// UX-09 的最小修正：把選會議室需要的事實，放到做選擇的那個地方。
const rooms = await (await fetch("/api/rooms")).json();
for (const li of document.querySelectorAll("#room li")) {
  const r = rooms.find((x) => x.id === li.dataset.v);
  li.textContent = `${r.name}（${r.capacity} 人，${r.equipment.join("、") || "無設備"}）`;
}
