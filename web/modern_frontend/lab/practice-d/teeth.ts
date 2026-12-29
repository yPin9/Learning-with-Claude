// 檢查器自己可靠嗎？把解答弄壞，每一種都要在指定的那一項變紅；另一種正確的寫法要全綠。
// 預設每種壞法只跑指定的那一項（快）；加 --full 會跑全部，看還有哪些項目一起變紅。
import fs from "node:fs";
import path from "node:path";
import { withBrowser } from "../tools/stage.ts";
import { checkPicker, checkTypes, type Item } from "./check.ts";

process.setMaxListeners(50); // 每次打包都會登記一個「結束時清掉暫存檔」
const HERE = import.meta.dirname, answer = fs.readFileSync(path.join(HERE, "solution/Picker.tsx"), "utf8");
const FULL = process.argv.includes("--full");
type Swap = [from: string, to: string];
type Break = { name: string; swaps: Swap[]; red: string };
const IME = "    if (e.nativeEvent.isComposing || e.keyCode === 229) return; // 輸入法正在用這個鍵；229 是給 Safari 的\n";
const ESC = "      case \"Escape\":\n        if (expanded) { e.preventDefault(); close(); }";

const BEHAVIOR: Break[] = [
  { name: "完全不管組字中的按鍵", swaps: [[IME, ""]], red: "組字中" },
  { name: "只看 isComposing", swaps: [[" || e.keyCode === 229", ""]], red: "Safari" },
  { name: "組字中也照樣篩選", swaps: [["if (!(e.nativeEvent as InputEvent).isComposing) search", "search"]], red: "組字中" },
  { name: "組完字忘了補篩選", swaps: [["onCompositionEnd={(e) => search(e.currentTarget.value)}", ""]], red: "組字中" },
  { name: "停在第幾項，存的是位置", swaps: [["shown.find((x) => keyOf(x) === at)", "shown[at === null ? -1 : Number(at)]"], ["setAt(next === undefined ? null : keyOf(next))", "setAt(String(to))"]], red: "資料變了" },
  { name: "把 value 抄進自己的 state", swaps: [["useControllable<T | null>({ value: given, defaultValue, onChange })", "useControllable<T | null>({ defaultValue: given ?? defaultValue, onChange })"]], red: "受控" },
  { name: "點選項時讓輸入框失去焦點", swaps: [["aria-labelledby={`${id}-label`} onMouseDown={(e) => e.preventDefault()}", "aria-labelledby={`${id}-label`}"]], red: "滑鼠" },
  { name: "id 寫死", swaps: [["id = useId()", 'id = "picker"']], red: "兩個選單" },
  { name: "清單打開才放朗讀區域", swaps: [['<output className="count">{open ? texts.count(shown.length) : ""}</output>', '{open && <output className="count">{texts.count(shown.length)}</output>}']], red: "朗讀區域" },
  { name: "每按一次就朗讀停在哪", swaps: [["texts.count(shown.length) : \"\"", "texts.count(shown.length) + (active === undefined ? \"\" : labelOf(active)) : \"\""]], red: "朗讀區域" },
  { name: "在元件裡面定義選項元件", swaps: [["  return (\n    <div className=\"picker\">", "  const Item = (p: React.ComponentProps<\"li\">) => <li {...p} />;\n  return (\n    <div className=\"picker\">"], ["<li key", "<Item key"], ["</li>", "</Item>"]], red: "60 間" },
  { name: "只換顏色，沒說停在哪", swaps: [[" aria-activedescendant={activeId}", ""]], red: "↓ 打開" },
  { name: "沒有把停著的那項捲進來", swaps: [["?.scrollIntoView({ block: \"nearest\" })", ""]], red: "60 間" },
  { name: "Esc 沒有攔，外層也收到", swaps: [[ESC, ESC.replace("e.preventDefault(); ", "")]], red: "Esc" },
  { name: "Esc 一律攔下", swaps: [[ESC, ESC.replace("if (expanded) ", "")]], red: "Esc" },
  { name: "Enter 選取時沒有擋送出", swaps: [["{ e.preventDefault(); choose(active); }", "{ choose(active); }"]], red: "Enter 選取" },
  { name: "打字就自動停在第一項", swaps: [["const active = expanded ? shown.find((x) => keyOf(x) === at) : undefined", "const active = expanded ? (shown.find((x) => keyOf(x) === at) ?? (query ? shown[0] : undefined)) : undefined"]], red: "Enter 沒有停" },
  { name: "拿輸入框裡的字去篩選", swaps: [["const shown = query === \"\" ? items : items.filter((x) => fold(searchOf(x)).includes(query))", "const shown = items.filter((x) => fold(searchOf(x)).includes(fold(text)))"]], red: "重新打開" },
  { name: "沒有結果時 aria-expanded 仍是 true", swaps: [["aria-expanded={expanded} aria-controls", "aria-expanded={open} aria-controls"]], red: "沒有符合" },
  { name: "元件裡寫死中文", swaps: [["open ? texts.count(shown.length)", "open ? shown.length ? `${shown.length} 間` : \"沒有符合的會議室\""]], red: "英文" },
];
const TYPES: Break[] = [
  { name: "型別：value 與 onChange 各自選填", swaps: [["PickerProps<T> = Control<T> & {", "PickerProps<T> = { value?: T | null; defaultValue?: T | null; onChange?: (item: T | null) => void } & {"]], red: "用錯" },
  { name: "型別：onChange 收 unknown", swaps: [["onChange: (item: T | null) => void; defaultValue?: never", "onChange: (item: unknown) => void; defaultValue?: never"]], red: "正確的寫法" },
];

/** 反過來：和規格不衝突的改法，一項都不該紅。三處差異放在同一份裡跑。 */
const HARMLESS: Break = {
  name: "清單搬到 body 底下、重新打開從選過的那項開始、篩選用 useDeferredValue", red: "", swaps: [
    ["import { useId,", "import { createPortal } from \"react-dom\";\nimport { useDeferredValue, useId,"],
    ["const shown = query === \"\" ?", "const later = useDeferredValue(query), shown = later === \"\" ?"], [".includes(query))", ".includes(later))"],
    ["(step === 1 ? 0 :", "(step === 1 ? Math.max(0, shown.findIndex((x) => value !== null && keyOf(x) === keyOf(value))) :"],
    ["{expanded && (\n        <ul", "{expanded && createPortal(\n        <ul"], ["</ul>\n      )}", "</ul>, document.body)}"],
  ],
};

const missed: string[] = [];
function judge(b: Break, items: Item[]): void {
  const red = items.filter((i) => !i.ok), hit = red.find((i) => i.name.includes(b.red));
  if (!hit) missed.push(b.name);
  console.log(`${b.name}${FULL ? `：${red.length} 項變紅（${red.map((i) => i.name.split(/[：，]/)[0]).join("、")}）` : ""}\n  ${hit ? `${hit.name.split(/[：，]/)[0]}｜${hit.detail.slice(0, 110)}` : `沒有抓到（${red.map((i) => i.name).join("、") || "全綠"}）`}`);
}
/** 寫出弄壞的版本。要換的地方必須剛好出現一次，否則就停：沒弄壞卻說「沒抓到」會誤導人。 */
async function withBroken<R>(b: Break, run: (file: string) => R | Promise<R>): Promise<R> {
  let code = answer;
  for (const [from, to] of b.swaps) { if (code.split(from).length !== 2) throw new Error(`「${b.name}」要換掉的地方在解答裡出現 ${code.split(from).length - 1} 次，應該是 1 次`); code = code.replace(from, () => to); }
  const dir = fs.mkdtempSync(path.join(HERE, "my-broken-"));
  process.once("exit", () => fs.rmSync(dir, { recursive: true, force: true }));
  try { fs.writeFileSync(path.join(dir, "Picker.tsx"), code); return await run(path.join(dir, "Picker.tsx")); }
  finally { fs.rmSync(dir, { recursive: true, force: true }); }
}

process.env.NODE_ENV = "development"; // 同時打包好幾份，先固定，免得互相改來改去
const results = new Map<Break, Item[]>(), alt = path.join(HERE, "alt/Picker.tsx");
let other: Item[] = [], harmless: Item[] = [];
await withBrowser(async (browser) => {
  const jobs = [async () => { other = await checkPicker(alt, browser); }, async () => { harmless = await withBroken(HARMLESS, (f) => checkPicker(f, browser)); }, ...BEHAVIOR.map((b) => async () => { results.set(b, await withBroken(b, (f) => checkPicker(f, browser, FULL ? undefined : b.red))); })];
  await Promise.all(Array.from({ length: 4 }, async () => { for (let j = jobs.shift(); j; j = jobs.shift()) await j(); })); // 一個瀏覽器，同時最多四頁
});
const wrong = [...checkTypes(alt), ...other, ...harmless].filter((i) => !i.ok);
if (!other.length || !harmless.length) throw new Error("正確的寫法沒有跑到");
console.log(wrong.length ? `正確的寫法被誤擋：${wrong.map((i) => `${i.name}：${i.detail}`).join("；")}` : `兩種正確的寫法：全綠\n  alt/Picker.tsx\n  ${HARMLESS.name}`);
for (const b of BEHAVIOR) judge(b, results.get(b) ?? []);
for (const b of TYPES) judge(b, await withBroken(b, checkTypes));
console.log(missed.length ? `沒抓到：${missed.join("、")}` : `${BEHAVIOR.length + TYPES.length} 種壞法都抓得到`);
process.exitCode = missed.length || wrong.length ? 1 : 0;
