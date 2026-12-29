export function formatDate(date: string): string {
  return new Date(date).toLocaleDateString("zh-TW", { month: "long", day: "numeric", weekday: "short" });
}
