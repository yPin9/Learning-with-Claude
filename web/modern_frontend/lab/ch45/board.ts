export const ROOMS_60 = Array.from({ length: 60 }, (_, i) => `room-${i + 1}`);
export const SLOTS = Array.from({ length: 24 }, (_, i) => `${String(8 + Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"}`);
