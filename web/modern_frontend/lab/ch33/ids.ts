import type { RscApp } from "../tools/rsc.ts";

/** 參照代號就在公開的 HTML 與 JavaScript 裡，任何人都讀得到。 */
export function fileId(app: RscApp): string {
  const id = [...app.client.values()].join("\n").match(/([0-9a-f]{8,})#renameBooking/)?.[1];
  if (!id) throw new Error("在瀏覽器端程式裡找不到 Server Function 的代號");
  return id;
}
