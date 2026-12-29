// 型別測試。標了「要紅」的地方必須報錯，其餘必須編得過。檢查器會把 CLIENT 換成你的檔案。
import { Picker, type Texts } from "CLIENT";
import type { Equal, Expect } from "../ch08/equal.ts";
import type { Room } from "../shared/domain.ts";

declare const rooms: readonly Room[], room: Room | null, texts: Texts;
const base = { label: "會議室", items: rooms, labelOf: (r: Room) => r.name, texts };
const id = (r: Room) => r.id;

export const right = [
  <Picker {...base} keyOf={id} />,
  <Picker {...base} keyOf={id} defaultValue={null} />,
  <Picker {...base} keyOf={id} value={room} onChange={(r) => { type T = Expect<Equal<typeof r, Room | null>>; void ({} as T); }} />,
  <Picker label="長度" items={[30, 60, 90]} keyOf={String} labelOf={(n) => `${n} 分鐘`} texts={texts} onChange={(n) => { type T = Expect<Equal<typeof n, number | null>>; void ({} as T); }} />,
];
export const wrong = [
  <Picker label="會議室" items={rooms} keyOf={(r) => r.code} labelOf={(r) => r.name} texts={texts} />, // 要紅：會議室沒有 code 這個欄位
  <Picker {...base} keyOf={id} value={room} />, // 要紅：給了 value 卻沒有 onChange，畫面永遠不會變
  <Picker {...base} keyOf={id} value={room} defaultValue={room} onChange={() => {}} />, // 要紅：value 和 defaultValue 只能給一個
  <Picker {...base} keyOf={id} value={30} onChange={() => {}} />, // 要紅：選到的東西要和選項同一種
  <Picker {...base} keyOf={id} texts={{ toggle: "全部" }} />, // 要紅：少了一句話，不能等上線才發現
  <Picker items={rooms} keyOf={id} labelOf={(r) => r.name} texts={texts} />, // 要紅：沒有標籤
];
