export const OPEN = 8 * 60;
export const toMinutes = (t) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };
