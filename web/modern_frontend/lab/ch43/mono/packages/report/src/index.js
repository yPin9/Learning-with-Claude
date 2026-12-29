import { toMinutes } from "@bei/domain";
export const hours = (start, end) => (toMinutes(end) - toMinutes(start)) / 60;
