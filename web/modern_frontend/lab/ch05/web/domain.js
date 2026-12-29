globalThis.domainRuns = (globalThis.domainRuns ?? 0) + 1; // 記錄這個檔案被執行幾次

export const toMinutes = (t) => {
  const [h, m] = t.split(":").map(Number);
  return h * 60 + m;
};
