// 起點：只有標籤和輸入框。型別也要改，現在它只收會議室，而且沒有檢查受控與不受控。
import type { Room } from "../../shared/domain.ts";

export type Texts = { toggle: string; count: (n: number) => string };

type PickerProps = {
  label: string;
  items: readonly Room[];
  keyOf: (item: Room) => string;
  labelOf: (item: Room) => string;
  detailOf?: (item: Room) => string;
  searchOf?: (item: Room) => string;
  value?: Room | null;
  defaultValue?: Room | null;
  onChange?: (item: Room | null) => void;
  texts: Texts;
};

export function Picker({ label }: PickerProps) {
  return (
    <div className="picker">
      <label>{label}<input type="text" /></label>
      <output className="count" />
    </div>
  );
}
