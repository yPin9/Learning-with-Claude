// 斷線時的取消：先記在裝置上，連上之後補送。
import { cancelBooking, RequestFailed } from "./api.ts";
import { setLine } from "./line.ts";
import { forget, postpone, postponed } from "./saved.ts";

const show = async () => setLine({ cancels: await postponed() });

export async function cancel(id: number): Promise<void> {
  try { await cancelBooking(id); } catch (e) {
    if (e instanceof RequestFailed) return; // 後端有回答，例如已經被取消了；重新讀取就會看到
    await postpone(id);
    await show();
  }
}
export async function keep(id: number): Promise<void> {
  await forget(id);
  await show();
}
/** 確定連得上之後才呼叫。回傳補送了幾筆。取消兩次和一次的結果相同，所以重複送也沒關係。 */
export async function flush(): Promise<number> {
  let sent = 0;
  for (const id of await postponed()) {
    try { await cancelBooking(id); } catch (e) { if (!(e instanceof RequestFailed)) break; } // 又斷線了，留著下次
    await forget(id);
    sent++;
  }
  await show();
  return sent;
}
