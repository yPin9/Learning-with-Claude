import { useState } from "react";

// 同一個檔案匯出元件，也匯出一個普通函式。
export const limit = () => 40;

export function Note() {
  const [text, setText] = useState("");
  return <label>備註 <input id="note" value={text} onChange={(e) => setText(e.target.value)} /></label>;
}
