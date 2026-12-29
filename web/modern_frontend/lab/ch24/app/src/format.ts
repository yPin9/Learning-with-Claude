// 會議日期沒有時區。用 UTC 讀，也用 UTC 寫，使用者電腦的時區就插不上手。
// 格式器建立一次重複用；放在模組最上層，因為語言目前固定。
const day = new Intl.DateTimeFormat("zh-TW", { month: "long", day: "numeric", weekday: "short", timeZone: "UTC" });
export const formatDate = (date: string): string => day.format(new Date(`${date}T00:00:00Z`));
