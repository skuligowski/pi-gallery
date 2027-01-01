import { expect, test } from '@playwright/test';

test('a user updates the library and sees the result', async ({ page }) => {
  await page.goto('/');
  const button = page.getByRole('button', { name: 'Update library' });
  await expect(page.getByText('Queue empty')).toBeVisible();
  const requested = page.waitForResponse(
    (response) => response.request().method() === 'POST',
  );
  await button.click();
  expect((await requested).status()).toBe(202);
  // Everything was indexed before the tests, so only the scan is counted.
  await expect(page.getByText('1 done')).toBeVisible({ timeout: 10_000 });
});

// Needs a real browser: jsdom has no layout.
test('large numbers fit on one line on a phone, as high as the button', async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.route('**/api/indexing', (route) =>
    route.fulfill({
      json: { waiting: 14980, running: 2, done: 10200, failed: 12 },
    }),
  );
  await page.goto('/');
  // Close to the fonts of phones; the default font of a CI machine is wider.
  await page.addStyleTag({ content: '* { font-family: Arial !important }' });
  const line = page.getByText('10,200 done · 14,982 waiting · 12 failed');
  await expect(line).toBeVisible();
  expect(await line.evaluate((p) => p.scrollWidth <= p.clientWidth)).toBe(true);
  const button = page.getByRole('button', { name: 'Update library' });
  const top = (await button.boundingBox())?.y;
  expect((await line.boundingBox())?.y).toBe(top);
});
