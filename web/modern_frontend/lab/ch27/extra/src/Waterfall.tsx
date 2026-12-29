// 三層巢狀的畫面，資料有兩種拿法：各元件出現後自己抓，或由路由在換頁時一起抓。
import { useEffect, useState, type ReactNode } from "react";
import { createBrowserRouter, Outlet, useLoaderData } from "react-router";
import { RouterProvider } from "react-router/dom";
import type { Booking, Room } from "../../shared/domain.ts";

const URLS = { rooms: "/api/rooms", day: "/api/bookings?date=2026-12-02", mine: "/api/bookings?owner=yijun" };
const get = async <T,>(url: string): Promise<T> => (await fetch(url)).json(); // 示範頁省略檢查，見 Ch 10

function useFetch<T>(url: string): T | null {
  const [data, setData] = useState<T | null>(null);
  useEffect(() => { get<T>(url).then(setData); }, [url]); // 網址固定，所以沒有競態
  return data;
}
function Rooms({ rooms, children }: { rooms: Room[]; children: ReactNode }) { return <><h1>{rooms.length} 間</h1>{children}</>; }
function Day({ rows, children }: { rows: Booking[]; children: ReactNode }) { return <><p>今天 {rows.length} 場</p>{children}</>; }
const Mine = ({ rows }: { rows: Booking[] }) => <p id="done">我訂了 {rows.length} 場</p>;

// 一、父元件拿到資料才畫出子元件，子元件出現後才開始抓。
const Wait = () => <p>讀取中…</p>;
export function FetchRooms() { const d = useFetch<Room[]>(URLS.rooms); return d ? <Rooms rooms={d}><FetchDay /></Rooms> : <Wait />; }
function FetchDay() { const d = useFetch<Booking[]>(URLS.day); return d ? <Day rows={d}><FetchMine /></Day> : <Wait />; }
function FetchMine() { const d = useFetch<Booking[]>(URLS.mine); return d ? <Mine rows={d} /> : <Wait />; }

// 二、路由看網址就知道會用到哪三層，三個 loader 同時開始。
const router = () => createBrowserRouter([{
  path: "/loader", HydrateFallback: Wait, loader: () => get<Room[]>(URLS.rooms), Component: () => <Rooms rooms={useLoaderData()}><Outlet /></Rooms>,
  children: [{
    loader: () => get<Booking[]>(URLS.day), Component: () => <Day rows={useLoaderData()}><Outlet /></Day>,
    children: [{ index: true, loader: () => get<Booking[]>(URLS.mine), Component: () => <Mine rows={useLoaderData()} /> }],
  }],
}]);
export const Loaders = () => { const [r] = useState(router); return <RouterProvider router={r} />; };
