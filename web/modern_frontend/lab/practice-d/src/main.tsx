// 檢查器與 play.ts 用的頁面。每個 ?case= 是一種使用情境，都只透過 props 使用你的元件。
import { StrictMode, useEffect, useRef, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { Picker, type Texts } from "@picker";
import { seedData } from "../../server/data.ts";
import type { Room } from "../../shared/domain.ts";
import "./page.css";

declare global {
  var __log: (string | null)[]; // onChange 收到什麼，依序記下
  var __submits: number;
}
globalThis.__log = [];
globalThis.__submits = 0;

const params = new URL(location.href).searchParams, now = params.get("case") ?? "form";
const few = seedData("normal").rooms, sixty = seedData("large").rooms;
// ?case=many&n=1000 會把 60 間重複到 n 間，給 speed.ts 量時間用。
const many = Array.from({ length: Number(params.get("n") ?? 60) }, (_, i): Room => ({ ...sixty[i % 60]!, id: `r${i + 1}`, name: `Room ${String(i + 1).padStart(2, "0")}` })); // 餘數一定在範圍內
const zh: Texts = { toggle: "顯示全部會議室", count: (n) => (n === 0 ? "沒有符合的會議室" : `${n} 間`) };
const plural = new Intl.PluralRules("en");
const en: Texts = { toggle: "Show all rooms", count: (n) => (n === 0 ? "No matching rooms" : `${n} ${plural.select(n) === "one" ? "room" : "rooms"}`) };
const EQUIPMENT: Record<string, string> = { 螢幕: "screen", 視訊設備: "video", 白板: "whiteboard" };

const log = (r: Room | null) => { globalThis.__log.push(r && r.id); };
const zhRoom = {
  keyOf: (r: Room) => r.id, labelOf: (r: Room) => r.name, texts: zh,
  detailOf: (r: Room) => [`${r.capacity} 人`, ...r.equipment].join("，"),
  searchOf: (r: Room) => [r.name, ...r.equipment].join(" "),
};
const enRoom = {
  keyOf: (r: Room) => r.id, labelOf: (r: Room) => r.name, texts: en,
  detailOf: (r: Room) => [`${r.capacity} seats`, ...r.equipment.map((x) => EQUIPMENT[x] ?? x)].join(", "),
  searchOf: (r: Room) => [r.name, ...r.equipment.map((x) => EQUIPMENT[x] ?? x)].join(" "),
};

function Form({ children }: { children: ReactNode }) {
  return (
    <form onSubmit={(e) => { e.preventDefault(); globalThis.__submits++; }}>
      {children}
      <label>主旨 <input id="title" /></label> <button id="send">送出</button>
    </form>
  );
}
function InDialog({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = ref.current; d?.showModal(); return () => d?.close(); }, []);
  return <dialog ref={ref} aria-label="訂會議室">{children}</dialog>;
}
/** 外面有自己的規則：Tokyo 不給選。元件要顯示外面記的，不是自己記的。 */
function Controlled() {
  const [room, setRoom] = useState<Room | null>(few[0] ?? null);
  return (
    <>
      <Picker label="會議室" items={few} {...zhRoom} value={room} onChange={(r) => { log(r); if (r?.id !== "tokyo") setRoom(r); }} />
      <button id="to-seoul" onClick={() => setRoom({ ...few[2]! })}>改成 Seoul</button> <button id="to-none" onClick={() => setRoom(null)}>清掉</button>
      <p id="outside">外面記的是 {room ? room.name : "（沒有）"}</p>
    </>
  );
}
/** 清單開著的時候，資料自己變了。用事件觸發，焦點才不會離開輸入框。 */
function Live() {
  const [rooms, setRooms] = useState(few);
  useEffect(() => {
    const change = (e: Event) => { const ids = (e as CustomEvent<string[]>).detail; setRooms(ids.map((id) => few.find((r) => r.id === id) ?? { id, name: "Osaka", capacity: 8, equipment: [] })); };
    addEventListener("rooms", change); // 只有檢查器會發這個事件，detail 一定是 id 陣列
    return () => removeEventListener("rooms", change);
  }, []);
  return <Picker label="會議室" items={rooms} {...zhRoom} onChange={log} />;
}

const CASES: Record<string, () => ReactNode> = {
  form: () => <Form><Picker label="會議室" items={few} {...zhRoom} onChange={log} /></Form>,
  default: () => <Form><Picker label="會議室" items={few} {...zhRoom} defaultValue={few[1]!} onChange={log} /></Form>,
  controlled: () => <Controlled />,
  dialog: () => <InDialog><Picker label="會議室" items={few} {...zhRoom} onChange={log} /></InDialog>,
  live: () => <Live />,
  two: () => <><Picker label="會議室" items={few} {...zhRoom} /><Picker label="備用會議室" items={few} {...zhRoom} /></>,
  many: () => <Form><Picker label="會議室" items={many} {...zhRoom} onChange={log} /></Form>,
  en: () => <Picker label="Room" items={few} {...enRoom} onChange={log} />,
};
document.documentElement.lang = now === "en" ? "en" : "zh-Hant";
const root = document.getElementById("root");
if (!root) throw new Error("index.html 少了 #root");
createRoot(root).render(
  <StrictMode>
    <h1>{now === "en" ? "Room picker" : "會議室選單"}</h1>
    {CASES[now]?.() ?? <p>沒有這個情境</p>}
    {now === "en" || <nav aria-label="情境">{Object.keys(CASES).map((c) => <a key={c} href={`?case=${c}`}>{c}</a>)}</nav>}
  </StrictMode>,
);
