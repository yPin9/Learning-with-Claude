// 乙組的前端：使用率。獨立建置、獨立部署，聽甲組發出來的事件。
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

export function Report() {
  const [name, setName] = useState("全部");
  useEffect(() => {
    const show = (e: Event) => setName((e as CustomEvent<{ name: string }>).detail.name); // 事件的形狀只靠兩組口頭約定，沒有檢查
    window.addEventListener("room:picked", show);
    return () => window.removeEventListener("room:picked", show);
  }, []);
  return <p>使用率：{name}</p>;
}

export function mount(el: HTMLElement): void {
  createRoot(el).render(<Report />);
}
