// 三個會出錯的地方。前兩個的錯誤訊息一模一樣，但在不同函式；第三個每次的訊息都不同。
export function openBooking(start: string | null) {
  return start!.split(":")[0];
}
export function openRoom(name: string | null) {
  return name!.split("-")[0];
}
export function findBooking(id: number): never {
  throw new Error(`找不到預約 ${id}`);
}
