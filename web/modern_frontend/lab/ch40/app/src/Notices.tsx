import { useData } from "./BoardContext.tsx";
import { useLine } from "./line.ts";

const clock = (at: number) => new Date(at).toLocaleString("zh-TW", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });

export function Notices() {
  const { reload } = useData();
  const { source, update } = useLine();
  return (
    <>
      {/* output 一直都在，內容變了報讀軟體才會唸（Ch 22） */}
      <output id="source">
        {source.is === "waiting" && `先顯示 ${clock(source.at)} 存的資料，新的還在路上。`}
        {source.is === "saved" && `這是 ${clock(source.at)} 的資料，現在連不上，別人之後的變動看不到。`}
        {source.is === "missing" && "連不上，這台裝置也沒有存過這一天。格子是空的不代表沒有人訂。"}
      </output>
      {source.is !== "live" && <button id="retry" type="button" onClick={reload}>再試一次</button>}
      {update && <button id="update" type="button" onClick={update}>有新版本，按這裡更新</button>}
    </>
  );
}
