import { OPEN, toMinutes } from "@bei/domain";
import { badge } from "@bei/ui";
export const line = (title, start) => `${badge(title)} 第 ${(toMinutes(start) - OPEN) / 30} 格`;
