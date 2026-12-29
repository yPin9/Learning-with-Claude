import { version } from "virtual:build";
import { render } from "./board.ts";

render();
document.body.dataset.build = version;
