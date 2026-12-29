import { describeBooking } from "./booking-eager.js";
export const OPEN = "08:00";
export function describeRoom(name) { return `${name}（${OPEN} 起）`; }
export const sample = () => describeBooking("週會", "Taipei");
