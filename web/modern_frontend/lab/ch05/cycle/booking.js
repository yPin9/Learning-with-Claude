import { describeRoom } from "./room.js";
export const describeBooking = (title, room) => `${title}＠${describeRoom(room)}`;
