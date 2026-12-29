// 直接把 React 裝進舊的 #room。舊的 book.js 也還在讀寫這個節點。
import { createRoot } from "react-dom/client";

const host = document.getElementById("room")!;
createRoot(host).render(
  <select aria-label="會議室" defaultValue="" onChange={(e) => { host.dataset.value = e.target.value; }}>
    <option value="">選擇空間</option>
    <option value="taipei">Taipei</option><option value="tokyo">Tokyo</option><option value="seoul">Seoul</option>
  </select>,
);
