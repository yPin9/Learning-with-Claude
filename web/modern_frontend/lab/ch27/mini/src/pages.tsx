// 三頁畫面。四種路由都用這一份，連結與表單從 ./adapter.tsx 拿。
import { useEffect, useRef, type ReactNode } from "react";
import type { Booking, Room } from "../../shared/domain.ts";
import { BookForm, Link } from "./adapter.tsx";
import { dayUrl, type Screen } from "./load.ts";

const format = new Intl.DateTimeFormat("zh-TW", { month: "long", day: "numeric", weekday: "short", timeZone: "UTC" });
const label = (date: string) => format.format(new Date(`${date}T00:00:00Z`));

let first = true; // 第一次載入由瀏覽器安排焦點，之後才輪到我們
/** 每一頁的外框：分頁標題，以及換頁後把焦點帶到大標題。只換日期時 path 不變，焦點留在原地。 */
function Page({ path, title, children }: { path: string; title: string; children: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (!first) heading.current?.focus({ preventScroll: true });
    first = false;
  }, [path]);
  return <><title>{`${title} · 會議室`}</title><h1 ref={heading} tabIndex={-1}>{title}</h1>{children}</>;
}

export function DayPage({ path, date, rooms, bookings }: { path: string; date: string; rooms: Room[]; bookings: Booking[] }) {
  return (
    <Page path={path} title={label(date)}>
      <nav><Link to={dayUrl(date, -1)} stay>前一天</Link> <Link to={dayUrl(date, 1)} stay>後一天</Link></nav>
      <ul id="rooms">
        {rooms.map((r) => (
          <li key={r.id} style={{ height: 40 }}>
            <Link to={`/rooms/${r.id}?date=${date}`}>{r.name}</Link> {bookings.filter((b) => b.room === r.id).length} 場
          </li>
        ))}
      </ul>
    </Page>
  );
}

export function RoomPage({ path, date, room, bookings }: { path: string; date: string; room: Room; bookings: Booking[] }) {
  return (
    <Page path={path} title={room.name}>
      <p>{room.capacity} 人，{label(date)}</p>
      <ul id="bookings">{bookings.map((b) => <li key={b.id}>{b.start}–{b.end} {b.title}</li>)}</ul>
      <BookForm key={path} room={room.id} date={date} />
      <Link to={dayUrl(date)}>回到這一天</Link>
    </Page>
  );
}

export const Missing = ({ path }: { path: string }) => <Page path={path} title="找不到這一頁"><Link to="/">回到今天</Link></Page>;
export const Broken = ({ path }: { path: string }) => <Page path={path} title="讀取失敗"><Link to="/">回到今天</Link></Page>;

export function View({ screen: s }: { screen: Screen }) {
  switch (s.page) {
    case "day": return <DayPage {...s} />;
    case "room": return <RoomPage {...s} />;
    case "missing": return <Missing path={s.path} />;
    case "broken": return <Broken path={s.path} />;
  }
}
