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
