import { expect, test } from "../fixtures.ts";

test("截圖", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("listitem")).toHaveCount(1);
  await expect(page).toHaveScreenshot("board.png");
});
test("無障礙快照", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("aside")).toMatchAriaSnapshot(`
    - heading "訂會議室"
    - combobox "會議室"
    - textbox "主旨"
    - button "送出"
    - heading "這天由我訂的"
    - list:
      - listitem:
        - text: /供應商來訪/
        - button "取消"
  `);
});
