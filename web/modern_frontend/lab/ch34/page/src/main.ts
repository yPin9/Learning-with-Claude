import { render } from "./board.ts";
import { find } from "./rooms.ts";

render();
document.querySelector("#osaka")!.addEventListener("click", () => find("Osaka")); // 沒有這一間，會丟錯
