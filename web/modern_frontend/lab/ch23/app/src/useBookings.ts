import { addTransitionType, startTransition, useCallback, useEffect, useRef, useState } from "react";
import type { Booking } from "../../shared/domain.ts";
import { getBookings } from "./api.ts";

// 動畫跟著「資料到了」發生，不跟著「按了按鈕」。競態與取消留給 Ch 25。
export function useBookings(date: string): { bookings: Booking[]; reload: () => void } {
  const [bookings, setBookings] = useState<Booking[]>([]);
  const shown = useRef(date); // 目前畫面上的預約屬於哪一天；只決定動畫方向，不影響內容
  const reload = useCallback(() => {
    getBookings(date).then((rows) => {
      startTransition(() => {
        if (date !== shown.current) addTransitionType(date > shown.current ? "later" : "earlier");
        shown.current = date;
        setBookings(rows);
      });
    });
  }, [date]);
  useEffect(reload, [reload]);
  return { bookings, reload };
}
