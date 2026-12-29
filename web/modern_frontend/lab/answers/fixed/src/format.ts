// 日期字串沒有時區。用 UTC 解析，也用 UTC 顯示，就不會被使用者電腦的時區帶走。
const day = new Intl.DateTimeFormat("zh-TW", { month: "long", day: "numeric", weekday: "short", timeZone: "UTC" });
export const formatDate = (date: string): string => day.format(new Date(`${date}T00:00:00Z`));
