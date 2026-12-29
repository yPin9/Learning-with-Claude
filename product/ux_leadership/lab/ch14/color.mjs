// WCAG 2.2 的相對亮度與對比；色覺缺損模擬用 Machado、Oliveira、Fernandes（2009）嚴重度 1.0 的矩陣。
export const rgb = (hex) => { const h = hex.length === 4 ? [...hex.slice(1)].map((c) => c + c).join("") : hex.slice(1); return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)); };
export const linear = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
const encode = (c) => { c = Math.min(1, Math.max(0, c)); return Math.round(255 * (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055)); };
export const luminance = (hex) => { const [r, g, b] = rgb(hex).map(linear); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
export const ratio = (a, b) => { const [x, y] = [luminance(a), luminance(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
export const show = (r) => (Math.floor(r * 100) / 100).toFixed(2); // 只捨不入：4.499 不能寫成 4.50

const CVD = {
  紅色覺異常: [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
  綠色覺異常: [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.01182, 0.04294, 0.968881]],
};
export const KINDS = Object.keys(CVD);
// 矩陣要乘在線性 RGB 上，乘完再編碼回 sRGB
export function simulate(hex, kind) {
  const v = rgb(hex).map(linear);
  return "#" + CVD[kind].map((row) => encode(row.reduce((s, k, i) => s + k * v[i], 0)).toString(16).padStart(2, "0")).join("");
}
// CIE76 色差：兩個顏色在 Lab 空間的直線距離，越小越難分
function lab(hex) {
  const [r, g, b] = rgb(hex).map(linear);
  const xyz = [(0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, 0.2126 * r + 0.7152 * g + 0.0722 * b, (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883];
  const [x, y, z] = xyz.map((t) => (t > 216 / 24389 ? Math.cbrt(t) : (24389 / 27 * t + 16) / 116));
  return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
}
export const difference = (a, b) => { const [p, q] = [lab(a), lab(b)]; return Math.hypot(...p.map((v, i) => v - q[i])); };
