// 最先想到的寫法：點連結時改網址、設 state。
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Go } from "./adapter.tsx";
import { load, type Screen } from "./load.ts";
import { View } from "./pages.tsx";

function App() {
  const [url, setUrl] = useState(location.href);
  const [screen, setScreen] = useState<Screen | null>(null);
  useEffect(() => {
    load(new URL(url), new AbortController().signal).then(setScreen);
  }, [url]);
  const go = (to: string) => {
    history.pushState(null, "", to);
    setUrl(location.href);
  };
  return <Go value={go}>{screen && <View screen={screen} />}</Go>;
}
createRoot(document.getElementById("root")!).render(<App />); // index.html 裡一定有 #root
