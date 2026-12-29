const list = document.querySelector("#list");
let rooms = [];
function render(q) {
  list.replaceChildren(...rooms.filter((r) => r.name.toLowerCase().includes(q.toLowerCase())).map((r) => {
    const card = document.createElement("div");
    card.className = "card";
    const img = document.createElement("img");
    img.src = `/img/${r.id}.svg?wait=600`;
    const p = document.createElement("p");
    p.textContent = `${r.name}　${r.capacity} 人　${r.equipment.join("、") || "無設備"}`;
    card.append(img, p);
    return card;
  }));
}
document.querySelector("#q").addEventListener("input", (e) => {
  const end = performance.now() + 300; // 模擬每次按鍵都在主執行緒重算整份索引
  while (performance.now() < end);
  render(e.target.value);
});
fetch("/api/rooms").then((r) => r.json()).then((r) => { rooms = r; render(""); });
setTimeout(() => {
  const b = document.createElement("div");
  b.className = "banner";
  b.textContent = "公告：12/24 下午 6 點後系統維護";
  document.querySelector("#notice").append(b);
}, 1200);
