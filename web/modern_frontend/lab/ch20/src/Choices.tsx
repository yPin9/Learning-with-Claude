// 一組選項：同樣的用法，兩種把「目前選了誰」交給孩子的方式。
import { Children, cloneElement, createContext, isValidElement, use, useId, useState, type ReactElement, type ReactNode } from "react";

type Group = { name: string; value: string; onChange: (v: string) => void };
type ChoiceProps = { value: string; children: ReactNode; group?: Group };
const Radio = ({ value, children, group }: ChoiceProps & { group: Group | undefined }) => (
  <label><input type="radio" name={group?.name} value={value} checked={group?.value === value} onChange={() => group?.onChange(value)} />{children}</label>
);

/** 甲：找出每個直接的孩子，複製一份並塞進 props。 */
export function CloneChoices({ legend, children }: { legend: string; children: ReactNode }) {
  const [value, onChange] = useState("30"), name = useId();
  return <fieldset><legend>{legend}</legend>{Children.map(children, (c) => (isValidElement(c) ? cloneElement(c as ReactElement<ChoiceProps>, { group: { name, value, onChange } }) : c))}</fieldset>;
}
export const CloneChoice = (p: ChoiceProps) => <Radio {...p} group={p.group} />;

/** 乙：放進 context，誰需要誰自己拿，中間隔幾層都可以。 */
const GroupContext = createContext<Group | null>(null);
export function Choices({ legend, children }: { legend: string; children: ReactNode }) {
  const [value, onChange] = useState("30"), name = useId();
  return <GroupContext value={{ name, value, onChange }}><fieldset><legend>{legend}</legend>{children}</fieldset></GroupContext>;
}
export function Choice(p: Omit<ChoiceProps, "group">) {
  const group = use(GroupContext);
  if (!group) throw new Error("<Choice> 要放在 <Choices> 裡面");
  return <Radio {...p} group={group} />;
}
