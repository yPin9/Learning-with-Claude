import { OPEN } from "./hours.ts";
import { Note, limit } from "./Note.tsx";
import { Search } from "./Search.tsx";

export function App() {
  return (
    <main>
      <p id="open">{OPEN} 開放，備註最多 {limit()} 字</p>
      <Search />
      <Note />
    </main>
  );
}
