/// <reference types="react-dom" />
// ↑ FragmentInstance 的方法宣告在 react-dom 的型別裡，只匯入 react-dom/client 看不到。
import { Fragment, StrictMode, useRef, useState, type FragmentInstance, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { Choice, Choices, CloneChoice, CloneChoices } from "./Choices.tsx";
import { Dialog, DialogActions, type Dismiss } from "./Dialog.tsx";
import { Copy, Length } from "./Length.tsx";
import { useRange } from "./range.ts";

const q = new URLSearchParams(location.search), show = q.get("show") ?? "dialog";
declare global { var log: string[] }
globalThis.log = [];

function DialogPage() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>取消週會</button>
      <output>{open ? "開著" : "關著"}</output>
      {open && (
        <Dialog title="取消週會？" dismiss={(q.get("dismiss") ?? "esc") as Dismiss /* 量測腳本只會給這三個值 */} onClose={() => { globalThis.log.push("onClose"); setOpen(false); }}>
          <p>同事會收到通知。</p>
          <DialogActions><button type="button" onClick={() => setOpen(false)}>保留</button></DialogActions>
        </Dialog>
      )}
    </>
  );
}

/** 外面的規則：最長 60 分。超過就不接受。 */
function LengthPage() {
  const Picker = q.get("how") === "copy" ? Copy : Length;
  const [value, setValue] = useState<number | undefined>(q.get("start") === "none" ? undefined : 30);
  return (
    <>
      <Picker value={value} onChange={(n) => { globalThis.log.push(`onChange ${n}`); if (n <= 60) setValue(n); }} />
      <button type="button" onClick={() => setValue(60)}>設成 60</button>
      <button type="button" onClick={() => setValue(undefined)}>清除</button>
      <output>{String(value)}</output>
    </>
  );
}

function ChoicesPage() {
  return (
    <>
      <CloneChoices legend="複製"><CloneChoice value="30">30 分</CloneChoice><div><CloneChoice value="60">60 分</CloneChoice></div></CloneChoices>
      <Choices legend="context"><Choice value="30">30 分</Choice><div><Choice value="60">60 分</Choice></div></Choices>
    </>
  );
}

function RangePage() {
  const board = useRange(), list = useRange(), times = ["14:00", "14:30", "15:00", "15:30"];
  return (
    <>
      <div id="board">{times.map((t) => <button key={t} type="button" className="slot" aria-label={t} {...board.itemProps(t)} />)}</div>
      <ul id="list">{times.map((t) => <li key={t}><button type="button" {...list.itemProps(t)}>{t}</button></li>)}</ul>
    </>
  );
}

/** 不加任何外層標籤，就能把焦點移到「這一組裡第一個能停的地方」。 */
function Group({ children }: { children: ReactNode }) {
  const ref = useRef<FragmentInstance>(null);
  return <><button type="button" onClick={() => ref.current?.focus()}>跳到第一欄</button><Fragment ref={ref}>{children}</Fragment></>;
}
const GroupPage = () => <Group><p>說明文字</p><label>主旨 <input id="title" /></label></Group>;

const Page = { dialog: DialogPage, length: LengthPage, choices: ChoicesPage, range: RangePage, group: GroupPage }[show] ?? DialogPage;
createRoot(document.getElementById("root")!).render(<StrictMode><Page /></StrictMode>); // index.html 裡一定有 #root
