// 修正 UX-13（版面跳動）與 UX-14（每按一鍵卡住 300 ms）。搜尋框的 label 與圖片的 alt 留給 Ch 32。
const list = document.querySelector("#list"), q = document.querySelector("#q");
let cards = [], index = null;

function draw(r) {
  const card = document.createElement("div");
  card.className = "card";
  const img = document.createElement("img");
  img.width = 640; img.height = 240; // 圖還沒到，瀏覽器就知道要留多高
  img.src = `/img/${r.id}.svg?wait=600`;
  const p = document.createElement("p");
  p.textContent = `${r.name}　${r.capacity} 人　${r.equipment.join("、") || "無設備"}`;
  card.append(img, p);
  return card;
}
// 卡片只畫一次，搜尋時切換顯示，圖片不會重新下載。索引還沒好就先全部顯示。
function show() {
  const word = q.value.toLowerCase();
  cards.forEach((c, i) => { c.hidden = index !== null && !index[i].includes(word); });
}

const pause = () => globalThis.scheduler?.yield?.() ?? new Promise((r) => setTimeout(r)); // 讓瀏覽器先處理按鍵與畫面
// 總工作量和原版按一次鍵相同（300 ms）。差別是整頁只做一次，而且切成 30 段，每段 10 ms。
async function buildIndex(rooms) {
  for (let i = 0; i < 30; i++) {
    const end = performance.now() + 10;
    while (performance.now() < end);
    await pause();
  }
  return rooms.map((r) => r.name.toLowerCase());
}

q.addEventListener("input", show);
fetch("/api/rooms").then((r) => r.json()).then(async (rooms) => {
  cards = rooms.map(draw);
  list.replaceChildren(...cards);
  index = await buildIndex(rooms);
  show(); // 建索引期間打的字，補篩一次
});
setTimeout(() => {
  const b = document.createElement("div");
  b.className = "banner";
  b.textContent = "公告：12/24 下午 6 點後系統維護";
  document.querySelector("#notice").append(b);
}, 1200);
