import { duration } from "./duration.js";
const withBuffer: number = duration("10:00", "11:00") + 10;
console.log(withBuffer);
