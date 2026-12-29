import { toMinutes } from "domain";

export const report = () => `今天可用 ${(toMinutes("20:00") - toMinutes("08:00")) / 60} 小時`;
