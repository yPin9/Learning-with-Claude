import { useMutation, useMutationState } from "@tanstack/react-query";
import type { Booking } from "../../shared/domain.ts";
import { cancelBooking } from "./api.ts";
import { client, refetchBookings, stillThere } from "./queries.ts";

const KEY = ["cancel"];

export function useCancel() {
  return useMutation({
    mutationKey: KEY,
    mutationFn: async (b: Booking) => {
      const problem = await cancelBooking(b.id).then(() => null, (e: unknown) => e);
      await refetchBookings(); // 不論成敗都問一次後端。等它回來才算結束，中間不會閃
      // 沒收到成功的回應，不代表沒取消掉。那一筆還在，才是真的失敗。
      if (problem && stillThere(b)) throw problem;
    },
  }, client);
}
/** 正在取消的那幾筆。快取裡還有它們，畫的時候扣掉；失敗時會自己回來。 */
export const useCanceling = () => useMutationState({ filters: { mutationKey: KEY, status: "pending" }, select: (m) => (m.state.variables as Booking).id }, client); // 只有 useCancel 用這個 key
