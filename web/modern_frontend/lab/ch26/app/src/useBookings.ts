import { useQuery } from "@tanstack/react-query";
import type { Booking } from "../../shared/domain.ts";
import { bookingsOn, client, refetchBookings } from "./queries.ts";
import { useCanceling } from "./useCancel.ts";

const NONE: Booking[] = [];

/** 介面和 Ch 25 相同。哪個元件要用就直接呼叫，同一天只會抓一次。 */
export function useBookings(date: string): { bookings: Booking[]; loading: boolean; failed: boolean; reload: () => void } {
  // isLoadingError：從來沒拿到過才算。重抓失敗時舊資料還在，照樣給人看
  const { data, isPending, isLoadingError } = useQuery(bookingsOn(date), client);
  const going = useCanceling();
  const rows = data ?? NONE;
  return { bookings: going.length ? rows.filter((b) => !going.includes(b.id)) : rows, loading: isPending, failed: isLoadingError, reload: refetchBookings };
}
