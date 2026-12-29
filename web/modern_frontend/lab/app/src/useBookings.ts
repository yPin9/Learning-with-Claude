import { useCallback, useEffect, useState } from "react";
import type { Booking } from "../../shared/domain.ts";
import { getBookings } from "./api.ts";

export function useBookings(date: string): { bookings: Booking[]; reload: () => void } {
  const [bookings, setBookings] = useState<Booking[]>([]);
  const reload = useCallback(() => {
    getBookings(date).then(setBookings);
  }, [date]);
  useEffect(reload, [reload]);
  return { bookings, reload };
}
