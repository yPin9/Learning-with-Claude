import { z } from "zod";
z.config({ jitless: true }); // zod 會試著用 new Function 加速，嚴格的政策會擋下並留下一筆違規（Ch 41）
