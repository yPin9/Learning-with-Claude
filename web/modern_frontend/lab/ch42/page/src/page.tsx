// 每一種出錯方式一個函式，由外面的腳本呼叫 globalThis.run("名稱")。
import { rootOptions } from "./monitor.ts";
import { Component, useState, type ReactNode } from "react";
import { createRoot, hydrateRoot } from "react-dom/client";
import { findBooking, openBooking, openRoom } from "./open.ts";

class Boundary extends Component<{ children: ReactNode }, { bad: boolean }> {
  override state = { bad: false };
  static getDerivedStateFromError() { return { bad: true }; }
  override render() { return this.state.bad ? <p>這一塊壞了</p> : this.props.children; }
}
function Bad(): ReactNode { throw new Error("渲染時壞掉"); }
function Click() { return <button type="button" onClick={() => { throw new Error("事件裡壞掉"); }}>按我</button>; }
function Page({ watched }: { watched: boolean }) {
  const [show, setShow] = useState("");
  Object.assign(globalThis, { show: setShow, watched });
  return <>{show === "bare" && <Bad />}{show === "boundary" && <Boundary><Bad /></Boundary>}<Click /></>;
}
const add = (tag: "img" | "script", src: string) => { document.body.append(Object.assign(document.createElement(tag), { src })); };
const ways: Record<string, (arg?: string) => unknown> = {
  渲染時丟出: () => (globalThis as unknown as { show(s: string): void }).show("bare"),
  渲染時丟出而且有錯誤邊界: () => (globalThis as unknown as { show(s: string): void }).show("boundary"),
  事件處理函式: () => document.querySelector("button")!.click(),
  計時器: () => setTimeout(() => { throw new Error("計時器裡壞掉"); }),
  "忘記接的 Promise": () => void Promise.reject(new Error("沒有人接")),
  丟出字串: () => setTimeout(() => { throw "阿哲績效改善面談"; }), // oxlint-disable-line no-throw-literal -- 示範
  "後端回 404": () => void fetch("/api/nothing"),
  圖片載入失敗: () => add("img", "/nothing.png"),
  "try／catch 之後只印出來": () => { try { openRoom(null); } catch (e) { console.error(e); } },
  水合時對不起來: () => hydrateRoot(document.getElementById("server")!, <p>瀏覽器</p>, new URLSearchParams(location.search).has("bare") ? {} : rootOptions),
  別的網域的腳本: (src) => add("script", src!),
  openBooking: () => setTimeout(() => openBooking(null)),
  openRoom: () => setTimeout(() => openRoom(null)),
  find: (id) => setTimeout(() => findBooking(Number(id))),
  storm: () => { let n = 0; const t = setInterval(() => { for (let i = 0; i < 100; i++) queueMicrotask(() => { throw new Error("每一格動畫都壞"); }); if (++n === 10) clearInterval(t); }, 20); },
};
Object.assign(globalThis, { run: (name: string, arg?: string) => { ways[name]!(arg); } });
const bare = new URLSearchParams(location.search).has("bare"); // 對照組：React 用預設值
createRoot(document.getElementById("root")!, bare ? {} : rootOptions).render(<Page watched={!bare} />);
