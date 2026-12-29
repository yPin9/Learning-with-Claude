type Booking = { id: number; title: string; owner: string };
export function Mine({ me, bookings }: { me: string; bookings: Booking[] }) {
  const mine = bookings.filter((b) => b.owner === me);
  return <section><h2>我的預約</h2><Count n={mine.length} /></section>;
}
function Count({ n }: { n: number }) {
  return n > 0 && <b>{n} 筆</b>;
}
