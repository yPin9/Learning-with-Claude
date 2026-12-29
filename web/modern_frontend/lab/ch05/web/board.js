import { toMinutes } from "domain"; // 沒有 ./，靠 import map 找到檔案

export const renderRow = (room, start) => `<li>${room} 第 ${(toMinutes(start) - 480) / 30 + 1} 格</li>`;
