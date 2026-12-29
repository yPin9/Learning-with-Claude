// 同樣三頁，用 React Router 8 的 data 模式。
import { createRoot } from "react-dom/client";
import { createBrowserRouter, Outlet, ScrollRestoration, useLoaderData, useLocation, useNavigation, useParams, useRouteLoaderData, type ActionFunctionArgs, type LoaderFunctionArgs } from "react-router";
import { RouterProvider } from "react-router/dom";
import type { Booking, Room } from "../../shared/domain.ts";
import { dateFrom, getDay, getRooms } from "./load.ts";
import { Broken, DayPage, Missing, RoomPage } from "./pages.tsx";

const rooms = ({ request }: LoaderFunctionArgs) => getRooms(request.signal);
async function day({ request }: LoaderFunctionArgs) {
  const date = dateFrom(new URL(request.url));
  return { date, bookings: await getDay(date, request.signal) };
}
async function book({ request }: ActionFunctionArgs) {
  const { room, date, title } = Object.fromEntries(await request.formData());
  const res = await fetch("/api/bookings", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ room, date, title, start: "18:00", end: "18:30" }) });
  return res.ok ? { saved: true, message: "訂好了" } : { saved: false, message: "沒有訂成" };
}

// 這兩個斷言靠下面的路由表保證：root 的 loader 是 rooms，兩個子路由的 loader 都是 day。
const useRooms = () => useRouteLoaderData("root") as Room[];
const useDay = () => useLoaderData() as { date: string; bookings: Booking[] };

function Shell() {
  const pending = useNavigation().state === "loading";
  return <><output id="pending">{pending ? "讀取中…" : ""}</output><Outlet /><ScrollRestoration /></>;
}
function Day() {
  return <DayPage path={useLocation().pathname} rooms={useRooms()} {...useDay()} />;
}
function OneRoom() {
  const { date, bookings } = useDay(), id = useParams().room, path = useLocation().pathname;
  const room = useRooms().find((r) => r.id === id);
  return room ? <RoomPage path={path} date={date} room={room} bookings={bookings.filter((b) => b.room === id)} /> : <Missing path={path} />;
}
const Failed = () => <Broken path={useLocation().pathname} />;
const Lost = () => <Missing path={useLocation().pathname} />;

const router = createBrowserRouter([
  {
    id: "root", path: "/", loader: rooms, Component: Shell, ErrorBoundary: Failed, HydrateFallback: () => <p>讀取中…</p>,
    children: [
      { index: true, loader: day, Component: Day, ErrorBoundary: Failed },
      { path: "rooms/:room", loader: day, action: book, Component: OneRoom, ErrorBoundary: Failed },
      { path: "*", Component: Lost },
    ],
  },
]);
createRoot(document.getElementById("root")!).render(<RouterProvider router={router} />); // index.html 裡一定有 #root
