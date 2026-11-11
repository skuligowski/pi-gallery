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

  test("WHEN a user opens / and the request to /api/health fails with a network error THEN the page shows 'Backend unreachable' and no version", async ({
    page,
  }) => {
    await page.route("**/api/health", (route) => route.abort());

    await page.goto("/");

    await expect(page.getByText("Backend unreachable")).toBeVisible();
    await expect(page.getByText(/version/i)).toHaveCount(0);
  });

  test("WHEN a user opens / and /api/health answers with status 500 THEN the page shows 'Backend unreachable' and no version", async ({
    page,
  }) => {
    await page.route("**/api/health", (route) =>
      route.fulfill({ status: 500, body: "boom" }),
    );

    await page.goto("/");

    await expect(page.getByText("Backend unreachable")).toBeVisible();
    await expect(page.getByText(/version/i)).toHaveCount(0);
  });

  test("WHEN /api/health answers with status 200 but the body is not a health response THEN the page shows 'Backend unreachable' and no version", async ({
    page,
  }) => {
    await page.route("**/api/health", (route) =>
      route.fulfill({
        status: 200,
        contentType: "text/html",
        body: "<html><body>Welcome to the proxy</body></html>",
      }),
    );

    await page.goto("/");

    await expect(page.getByText("Backend unreachable")).toBeVisible();
    await expect(page.getByText(/version/i)).toHaveCount(0);
  });

  test("WHEN the start page has loaded and the request to /api/health has not answered yet THEN the page shows 'Checking backend…'", async ({
    page,
  }) => {
    let release: () => void = () => {};
    const held = new Promise<void>((resolve) => {
      release = resolve;
    });
    await page.route("**/api/health", async (route) => {
      await held;
      await route.abort().catch(() => {});
    });

    await page.goto("/");

    await expect(page.getByText("Checking backend…")).toBeVisible();
    await expect(page.getByText("Backend unreachable")).toHaveCount(0);

    release();
  });
});
