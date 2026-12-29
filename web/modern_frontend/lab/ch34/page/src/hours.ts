const two = (n: number): string => String(n).padStart(2, "0");

export function label(minutes: number): string {
  return `${two(Math.floor(minutes / 60))}:${two(minutes % 60)}`;
}

// 沒有人匯入這一個。
export function weekday(date: string): string {
  return ["日", "一", "二", "三", "四", "五", "六"][new Date(`${date}T00:00Z`).getUTCDay()] ?? "";
}
