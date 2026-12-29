// 下一版：前面多了一個功能，後面每一行都往下移，錯誤還沒修。
const names = new Map([["taipei", "台北"], ["tokyo", "東京"]]);
export function cityName(id: string) {
  return names.get(id) ?? id;
}

export function openBooking(start: string | null) {
  console.debug(cityName("taipei"));
  return start!.split(":")[0];
}
export function openRoom(name: string | null) {
  return name!.split("-")[0];
}
export function findBooking(id: number): never {
  throw new Error(`找不到預約 ${id}`);
}
