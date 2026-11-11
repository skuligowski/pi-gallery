import { expect, test } from "@playwright/test";

test.describe("health-check", () => {
  test("WHEN a user opens / while the backend is running THEN the page shows the heading 'pi-gallery' and 'Backend connected (version 0.1.0)'", async ({
    page,
  }) => {
    await page.goto("/");

    await expect(
      page.getByRole("heading", { name: "pi-gallery" }),
    ).toBeVisible();
    await expect(
      page.getByText("Backend connected (version 0.1.0)"),
    ).toBeVisible();
  });
});
