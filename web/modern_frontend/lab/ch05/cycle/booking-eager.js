// 和 booking.js 只差一處：載入時就用到對方的 const。
import { OPEN, describeRoom } from "./room-eager.js";
export const EARLIEST = `最早 ${OPEN}`;
export const describeBooking = (title, room) => `${title}＠${describeRoom(room)}，${EARLIEST}`;
