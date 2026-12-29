// 最小的檢查彙總器。一項都沒檢查到也算失敗：「0 個問題」和「沒有量到」長得一樣，不能混在一起。
let passed = 0;
const failed: string[] = [];

export function check(name: string, ok: boolean, detail = ""): boolean {
  console.log(`${ok ? "通過" : "失敗"}  ${name}${detail ? `：${detail}` : ""}`);
  if (ok) passed++; else failed.push(name);
  return ok;
}

export function finish(): void {
  const total = passed + failed.length;
  console.log(total === 0 ? "失敗：沒有執行任何檢查" : `${passed}/${total} 通過`);
  process.exitCode = total === 0 || failed.length ? 1 : 0;
}
