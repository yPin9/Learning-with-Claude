// 推論從哪裡來：每個出現 T 的參數都是線索。
function pair<T>(a: T, b: T): T[] { return [a, b]; }
pair("tokyo", 12); // 錯 TS2345
const p1 = pair("tokyo", "seoul");
//    ^?
const p2 = pair<string | number>("tokyo", 12); // 明說就可以
//    ^?

// 約束不只是限制，也會影響推論：有 extends string，字面值就留下來。
const loose = <T>(v: T[]): T[] => v;
const tight = <T extends string>(v: T[]): T[] => v;
const exact = <const T extends readonly unknown[]>(v: T): T => v;
const l = loose(["list", "grid"]);
//    ^?
const t = tight(["list", "grid"]);
//    ^?
const e = exact(["list", "grid", { cols: 24 }]);
//    ^?

// 不該當線索的參數，用 NoInfer 關掉。
const chooseLoose = <T extends string>(options: T[], fallback: T): T => options[0] ?? fallback;
const choose = <T extends string>(options: T[], fallback: NoInfer<T>): T => options[0] ?? fallback;
const wrong = chooseLoose(["list", "grid"], "gird"); // 拼錯，但 T 被撐大了
//    ^?
choose(["list", "grid"], "gird"); // 錯 TS2345

// 沒有線索時
const nothing = loose([]);
//    ^?
const made = new Set();
//    ^?
console.log(p1, p2, l, t, e, wrong, nothing, made);
