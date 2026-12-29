// 會動的部分都在這裡：讀 API、聽事件、把 render 的結果放進畫面。
import { render } from "./render.ts";
import { initial } from "./state.ts";

document.querySelector("#app")!.innerHTML = render(initial);
