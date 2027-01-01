import { expect, test } from '@playwright/test';

test('a user starts indexing from the start page', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Start indexing' }).click();
  await expect(page.getByText('Indexing requested.')).toBeVisible();
});
