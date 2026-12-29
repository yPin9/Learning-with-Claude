// 四個布林＝16 種組合。畫面只設計了 4 種，其他 12 種會畫出什麼？
type Flags = { loading: boolean; refreshing: boolean; failed: boolean; hasData: boolean };

// 常見寫法：每個旗標管自己那一塊畫面。
export function draw(f: Flags): string {
  const parts: string[] = [];
  if (f.loading) parts.push("轉圈圈");
  if (f.failed) parts.push("載入失敗");
  if (f.refreshing) parts.push("更新中");
  if (f.hasData) parts.push("格子");
  return parts.join("＋") || "一片空白";
}
const designed = new Set(["轉圈圈", "格子", "更新中＋格子", "載入失敗"]);

const all: Flags[] = Array.from({ length: 16 }, (_, n) => ({ loading: !!(n & 8), refreshing: !!(n & 4), failed: !!(n & 2), hasData: !!(n & 1) }));
const bad = all.map(draw).filter((s) => !designed.has(s));
console.log(`${all.length} 種組合，設計過 ${all.length - bad.length} 種，沒人設計過 ${bad.length} 種：`);
for (const s of bad) console.log(`  ${s}`);

// 不必故意，照正常流程走就會掉進去：第一次失敗，按重試，成功了。
let f: Flags = { loading: true, refreshing: false, failed: false, hasData: false };
const step = (what: string, patch: Partial<Flags>): void => { f = { ...f, ...patch }; console.log(`${what} → ${draw(f)}`); };
step("打開頁面", {});
step("請求失敗", { loading: false, failed: true });
step("按下重試", { loading: true });
step("這次成功", { loading: false, hasData: true });
if (bad.length !== 12) process.exitCode = 1;
