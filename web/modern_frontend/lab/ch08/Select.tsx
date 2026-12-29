// 泛型元件：選項是什麼型別，選到的就是什麼型別。
import { useState } from "react";
import type { Room } from "../shared/domain.ts";

type SelectProps<T> = {
  items: readonly T[];
  value: T | null;
  onChange: (item: T) => void;
  keyOf: (item: T) => string;
  labelOf: (item: T) => string;
};

export function Select<T>({ items, value, onChange, keyOf, labelOf }: SelectProps<T>) {
  return (
    <select
      value={value === null ? "" : keyOf(value)}
      onChange={(e) => {
        const picked = items.find((x) => keyOf(x) === e.target.value);
        if (picked !== undefined) onChange(picked);
      }}
    >
      <option value="">請選擇</option>
      {items.map((x) => <option key={keyOf(x)} value={keyOf(x)}>{labelOf(x)}</option>)}
    </select>
  );
}

export function RoomPicker({ rooms }: { rooms: Room[] }) {
  const [room, setRoom] = useState<Room | null>(null);
  const wrong = <Select items={rooms} value={room} onChange={setRoom} keyOf={(r) => r.code} labelOf={(r) => r.name} />; // 錯 TS2339
  void wrong;
  return (
    <>
      <Select items={rooms} value={room} onChange={setRoom} keyOf={(r) => r.id} labelOf={(r) => `${r.name}（${r.capacity} 人）`} />
      <Select items={[30, 60, 90]} value={60} onChange={(n) => n.toFixed(0)} keyOf={String} labelOf={(n) => `${n} 分鐘`} />
    </>
  );
}

export function Broken() {
  const [list, setList] = useState([]);
  //     ^?
  return <button type="button" onClick={() => setList([1])}>{list.length}</button>; // 錯 TS2322
}
