import { useEffect, useRef } from "react";
import type { Booking, Room } from "../../shared/domain.ts";

/** 出現在畫面上就打開，關掉時通知外層。關閉後把焦點還給原本的格子，由瀏覽器做。 */
export function Details({ booking, rooms, onClose }: { booking: Booking | undefined; rooms: Room[]; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = dialog.current;
    d?.showModal();
    return () => d?.close();
  }, []);
  // 收到 close 時再看一次現況：StrictMode 的開發版會「開、關、再開」，遲到的事件不能算數（Ch 20）。
  return (
    <dialog ref={dialog} onClose={(e) => { if (!e.currentTarget.open) onClose(); }} aria-labelledby="details-title">
      <h2 id="details-title">{booking ? booking.title : "這筆預約剛剛被取消了"}</h2>
      {booking && (
        <p>
          {rooms.find((r) => r.id === booking.room)?.name} {booking.start}–{booking.end}
          <br />預約人 {booking.owner}{booking.bookedFor && `，替 ${booking.bookedFor} 訂`}
        </p>
      )}
      <form method="dialog"><button>關閉</button></form>
    </dialog>
  );
}
