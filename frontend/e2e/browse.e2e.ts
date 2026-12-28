import { expect, test } from '@playwright/test';

test('a user walks from the drives to a photo, back, up and by a copied address', async ({
  page,
}) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Sample Photos' }).click();
  await page.getByRole('link', { name: '2024' }).click();
  await page.getByRole('link', { name: '07 Summer' }).click();
  const beach = page.getByRole('img', { name: 'beach.jpg' });
  await expect(beach).toBeVisible();
  await expect(beach).toHaveJSProperty('naturalWidth', 400);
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
  await expect(beach).toBeVisible();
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
        files: [{ name: `${name}.jpg`, kind: 'photo', thumbnailUrl: null }],
      },
    }),
  );
  await page.goto('/library/long');
  await expect(page.getByText(`${name}.jpg`)).toBeVisible();

  expect(
    await page.evaluate('document.documentElement.scrollWidth'),
  ).toBeLessThanOrEqual(375);
});

test('the grid shows three squares in a row on a phone and more on a laptop', async ({
  page,
}) => {
  await page.route('**/api/directories/many', (route) =>
    route.fulfill({
      json: {
        name: 'Many',
        parents: [],
        directories: [],
        files: Array.from({ length: 20 }, (_, index) => ({
          name: `${index}.mp4`,
          kind: 'video',
          thumbnailUrl: null,
        })),
      },
    }),
  );
  const tiles = page.getByRole('main').getByRole('list').last();
  const firstRow = async () => {
    const boxes = await Promise.all(
      (await tiles.getByRole('listitem').all()).map((tile) =>
        tile.boundingBox(),
      ),
    );
    return boxes.filter((box) => box?.y === boxes[0]?.y);
  };

  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto('/library/many');
  await expect(page.getByText('19.mp4')).toBeVisible();
  const phone = await firstRow();
  expect(phone).toHaveLength(3);
  expect(phone[0]?.x).toBe(0);
  expect(phone[0]?.width).toBeCloseTo(phone[0]?.height ?? 0, 0);
  expect(
    await page.evaluate('document.documentElement.scrollWidth'),
  ).toBeLessThanOrEqual(375);

  await page.setViewportSize({ width: 1280, height: 800 });
  expect((await firstRow()).length).toBeGreaterThan(5);
});
