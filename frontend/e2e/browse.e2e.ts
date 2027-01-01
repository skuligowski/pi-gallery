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
  const waves = page.getByRole('link', { name: 'waves.mp4 Video' });
  await expect(waves.getByRole('img', { name: 'waves.mp4' })).toHaveJSProperty(
    'naturalWidth',
    400,
  );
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
        files: [
          {
            name: `${name}.jpg`,
            kind: 'photo',
            thumbnailUrl: null,
            previewUrl: null,
            takenAt: '2024-07-12T14:03:22',
          },
        ],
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
          previewUrl: null,
          takenAt: '2024-07-12T14:03:22',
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

test('a user opens a file, swipes to the next one, turns the phone and closes the viewer', async ({
  page,
}) => {
  const names = Array.from(
    { length: 60 },
    (_, index) => `${index} 100% #?.mp4`,
  );
  await page.route('**/api/directories/many', (route) =>
    route.fulfill({
      json: {
        name: 'Many',
        parents: [],
        directories: [],
        files: names.map((name) => ({
          name,
          kind: 'video',
          thumbnailUrl: null,
          previewUrl: null,
          takenAt: '2024-07-12T14:03:22',
        })),
      },
    }),
  );
  const viewer = page.getByRole('dialog');
  const strip = viewer.getByRole('list');
  const tile = (index: number) =>
    page.getByRole('link', { name: names[index], exact: false }).last();
  const isAt = async (index: number) => {
    await expect(viewer).toHaveAccessibleName(names[index] ?? '');
    await expect(viewer.getByText(names[index] ?? '')).toBeInViewport({
      ratio: 1,
    });
  };

  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto('/library/many');
  await tile(40).scrollIntoViewIfNeeded();
  const scrolled = await page.evaluate('window.scrollY');
  await tile(40).click();
  await isAt(40);

  await strip.evaluate((list) => list.scrollBy({ left: list.clientWidth }));
  await isAt(41);
  await page.setViewportSize({ width: 667, height: 375 });
  await isAt(41);
  await page.setViewportSize({ width: 375, height: 667 });
  await isAt(41);
  await page.reload();
  await isAt(41);

  await page.keyboard.press('Escape');
  await expect(viewer).toBeHidden();
  await expect(page).toHaveURL(/\/library\/many$/);
  await expect(tile(41)).toBeInViewport({ ratio: 1 });

  // Without a reload the grid stays exactly where it was.
  await tile(40).click();
  await isAt(40);
  const before = await page.evaluate('window.scrollY');
  await viewer.getByRole('button', { name: 'Close' }).click();
  await expect(viewer).toBeHidden();
  expect(await page.evaluate('window.scrollY')).toBe(before);
  expect(scrolled).toBeGreaterThan(0);
});

test('a photo opens as its uncropped preview', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Sample Photos' }).click();
  await page.getByRole('link', { name: '2024' }).click();
  await page.getByRole('link', { name: '07 Summer' }).click();
  await page.getByRole('link', { name: 'beach.jpg' }).click();
  const photo = page
    .getByRole('dialog')
    .getByRole('img', { name: 'beach.jpg' });
  await expect(photo).toHaveAttribute('src', /\/preview\?v=/);
  await expect(photo).not.toHaveJSProperty('naturalWidth', 0);
  await page.goBack();
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(page).toHaveTitle('07 Summer');
});

test('a user plays a video, which loads only after the tap', async ({
  page,
}) => {
  const originals: string[] = [];
  page.on('request', (request) => {
    if (request.url().includes('/original')) {
      originals.push(request.url());
    }
  });
  await page.goto('/');
  await page.getByRole('link', { name: 'Sample Photos' }).click();
  await page.getByRole('link', { name: '2024' }).click();
  await page.getByRole('link', { name: '07 Summer' }).click();
  await page.getByRole('link', { name: 'waves.mp4' }).click();
  const viewer = page.getByRole('dialog');
  const preview = viewer.getByRole('img', { name: 'waves.mp4' });
  await expect(preview).toHaveJSProperty('naturalWidth', 640);
  expect(originals).toEqual([]);

  await viewer.getByRole('button', { name: 'Play' }).click();
  const video = viewer.locator('video');
  await expect(video).toHaveJSProperty('videoWidth', 640);
  await expect
    .poll(() =>
      page.evaluate<number>("document.querySelector('video').currentTime"),
    )
    .toBeGreaterThan(0.2);
  expect(originals).not.toEqual([]);

  await page.keyboard.press('ArrowRight');
  await expect(viewer.getByRole('img', { name: 'beach.jpg' })).toBeVisible();
  await expect(video).toHaveCount(0);
});
