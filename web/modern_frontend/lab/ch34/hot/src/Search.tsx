import { useEffect, useState } from "react";

export function Search() {
  const [text, setText] = useState("");
  useEffect(() => { console.log("effect：開始訂閱"); }, []);
  return <label>找會議室 <input id="search" value={text} onChange={(e) => setText(e.target.value)} /></label>;
}
