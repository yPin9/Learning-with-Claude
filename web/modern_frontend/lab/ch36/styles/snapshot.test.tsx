// 寫法四：把整段 HTML 存起來比。
import { screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { MyList } from "@app/MyList.tsx";
import { backend, show } from "../support.tsx";

test("快照", async () => {
  await backend();
  show(<MyList />);
  await screen.findByText(/供應商來訪/);
  expect(document.querySelector("#mine")).toMatchInlineSnapshot(`
    <section
      id="mine"
    >
      <h2>
        這天由我訂的
      </h2>
      <ul>
        <li
          data-id="6"
        >
          <span>
            16:30
            –
            18:00
             
            供應商來訪
          </span>
          <input
            placeholder="給自己的備註"
          />
          <button
            type="button"
          >
            取消
          </button>
        </li>
      </ul>
    </section>
  `);
});
