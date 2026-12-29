import "server-only"; // 這一行讓瀏覽器端匯入它時打包失敗
// 假裝這裡連著資料庫。這個檔案和它匯入的東西不該出現在瀏覽器。
import { seedData } from "../server/data.ts";

/** 虛構的連線。字串拿來檢查有沒有外洩。 */
function connect(url: string) {
  if (!URL.canParse(url)) throw new Error("連線字串格式錯誤");
  return seedData("normal");
}
const db = connect("postgres://board:s3cret@db.internal/rooms");

export async function rooms() { return db.rooms; }
export async function bookingsOn(date: string) { return db.bookings.filter((b) => b.date === date); }
