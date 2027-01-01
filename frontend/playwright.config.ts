import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { defineConfig, devices } from '@playwright/test';

const backendUrl = 'http://127.0.0.1:18000';
const piGallery = '../backend/.venv/bin/pi-gallery';
const uiUrl = 'http://127.0.0.1:15173';
const gracefulShutdown = { signal: 'SIGTERM', timeout: 5000 } as const;
const dataDir = mkdtempSync(join(tmpdir(), 'pi-gallery-e2e-'));
process.on('exit', () => rmSync(dataDir, { recursive: true, force: true }));
const drives = [
  {
    id: 'sample',
    name: 'Sample Photos',
    path: resolve('../sample-library/sample'),
  },
];

export default defineConfig({
  testDir: 'e2e',
  // Named *.e2e.ts so vitest does not pick the files up.
  testMatch: '**/*.e2e.ts',
  // A stray test.only must fail the run, locally and in CI.
  forbidOnly: true,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: { baseURL: uiUrl },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'webkit', use: { ...devices['Desktop Safari'] } },
  ],
  webServer: [
    {
      // The thumbnails are made before the tests start; then the Indexer waits for
      // work next to Web.
      command: `${piGallery} indexer enqueue && ${piGallery} indexer run && { ${piGallery} indexer run --watch & exec ${piGallery} web; }`,
      env: {
        PI_GALLERY_HOST: '127.0.0.1',
        PI_GALLERY_PORT: '18000',
        PI_GALLERY_DATA_DIR: dataDir,
        PI_GALLERY_DRIVES: JSON.stringify(drives),
      },
      url: `${backendUrl}/api/health`,
      reuseExistingServer: false,
      gracefulShutdown,
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 15173 --strictPort',
      url: `${uiUrl}/`,
      env: { PI_GALLERY_API_URL: backendUrl },
      reuseExistingServer: false,
      gracefulShutdown,
    },
  ],
});
