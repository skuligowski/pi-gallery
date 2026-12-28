import { expect, test } from '@playwright/test';

test('a user walks from the drives to a photo, back, up and by a copied address', async ({
  page,
}) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Sample Photos' }).click();
  await page.getByRole('link', { name: '2024' }).click();
  await page.getByRole('link', { name: '07 Summer' }).click();
  await expect(page.getByText('beach.jpg')).toBeVisible();
  await expect(page).toHaveTitle('07 Summer');
  const address = page.url();

  await page.goBack();
  await expect(page).toHaveTitle('2024');
  await expect(page.getByRole('link', { name: '12 Christmas' })).toBeVisible();

  await page
    .getByRole('navigation')
    .getByRole('link', { name: 'Sample Photos' })
    .click();
  await expect(page).toHaveTitle('Sample Photos');

  await page.goto(address);
  await expect(page.getByText('beach.jpg')).toBeVisible();
});

// Needs a real browser: jsdom has no layout.
test('a long directory name does not make a phone page scroll sideways', async ({
  page,
}) => {
  const name = 'Holidays_'.repeat(30);
  await page.setViewportSize({ width: 375, height: 667 });
  await page.route('**/api/directories/long', (route) =>
    route.fulfill({
      json: {
        name,
        parents: [{ name, directoryId: 'parent' }],
        directories: [{ name, directoryId: 'child' }],
        files: [{ name: `${name}.jpg`, kind: 'photo' }],
      },
    }),
  );
  await page.goto('/library/long');
  await expect(page.getByText(`${name}.jpg`)).toBeVisible();

  expect(
    await page.evaluate('document.documentElement.scrollWidth'),
  ).toBeLessThanOrEqual(375);
});
