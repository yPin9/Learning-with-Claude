// 編輯表單的初始值來自 props。換一筆之後，欄位裡是誰的內容？
import { useEffect, useState } from "react";
import { count, reset } from "./count.ts";

type Item = { id: number; title: string; bookedFor: string };
const items: Item[] = [{ id: 1, title: "週會", bookedFor: "" }, { id: 2, title: "客戶簡報", bookedFor: "Kevin" }];

function Fields({ item, how }: { item: Item; how: string }) {
  count();
  const [title, setTitle] = useState(item.title);
  const [bookedFor, setBookedFor] = useState(item.bookedFor);
  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- 示範不建議的寫法
    if (how === "effect") setTitle(item.title); // 故意漏掉 bookedFor，這是最常見的錯
  }, [how, item]);
  const [seen, setSeen] = useState(item);
  if (how === "render" && item !== seen) { // 渲染途中比對上一次的 props
    setSeen(item);
    setTitle(item.title);
    setBookedFor(item.bookedFor);
  }
  return (
    <form>
      <input name="title" value={title} onChange={(e) => setTitle(e.target.value)} />
      <input name="bookedFor" value={bookedFor} onChange={(e) => setBookedFor(e.target.value)} />
      <output>{`存檔會送出 #${item.id} ${title}／替 ${bookedFor || "（自己）"}`}</output>
    </form>
  );
}

export function Edit({ how }: { how: string }) {
  const [id, setId] = useState(2);
  const item = items.find((x) => x.id === id)!; // id 只會是清單裡的
  return (
    <>
      {items.map((x) => <button key={x.id} type="button" onClick={() => { reset(); setId(x.id); }}>{x.title}</button>)}
      {how === "key" ? <Fields key={item.id} item={item} how={how} /> : <Fields item={item} how={how} />}
    </>
  );
}
