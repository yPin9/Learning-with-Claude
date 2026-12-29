// 相等、預設值、複製：每一行都先猜再看。
const show = (label: string, v: unknown) => console.log(`${label}  →  ${JSON.stringify(v) ?? String(v)}`);

show('"Tokyo" === "Tokyo"', "Tokyo" === ("Tokyo" as string));
const a = { id: 5 }, b = { id: 5 }, c = a;
show("a === b（內容相同的兩個物件）", a === b);
show("a === c（c = a）", a === c);
show("NaN === NaN", Number("x") === Number("x"));
show("Object.is(NaN, NaN)", Object.is(NaN, NaN));

const settings: { latency: number; title: string; owner?: { name: string } | null } = { latency: 0, title: "", owner: null };
show("latency || 100", settings.latency || 100);
show("latency ?? 100", settings.latency ?? 100);
show('title ?? "（無主旨）"', settings.title ?? "（無主旨）");
show("owner?.name", settings.owner?.name);

const original = { at: new Date(0), note: undefined, tags: new Set(["a"]) };
const viaJson = JSON.parse(JSON.stringify(original)) as Record<string, unknown>;
const viaClone = structuredClone(original);
console.log(`JSON 來回：at 變成 ${typeof viaJson.at}，note ${"note" in viaJson ? "還在" : "不見了"}，tags 是 ${JSON.stringify(viaJson.tags)}`);
console.log(`structuredClone：at 是 ${viaClone.at.constructor.name}，note ${"note" in viaClone ? "還在" : "不見了"}，tags 有 ${viaClone.tags.size} 個`);

class Greeter {
  name = "怡君";
  hello() { return `我是 ${this?.name}`; }
}
const g = new Greeter();
const loose = g.hello;
console.log(`g.hello()：${g.hello()}；拿出來再呼叫：${loose()}；包一層箭頭函式：${(() => g.hello())()}`);
