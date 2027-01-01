// @vitest-environment jsdom
import { act, cleanup, fireEvent, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { IndexingStatus } from '../api/client';
import { renderAt } from '../testing/renderAt';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('health-check', () => {
  it.each([
    ['a network error', () => Promise.reject(new TypeError('Failed to fetch'))],
    [
      'status 500',
      () =>
        Promise.resolve(
          new Response(JSON.stringify({ status: 'ok', version: '0.1.0' }), {
            status: 500,
          }),
        ),
    ],
  ])(
    "WHEN a user opens / and the request to /api/health fails with %s THEN the page shows 'Backend unreachable' and no version",
    async (_name, impl) => {
      vi.stubGlobal('fetch', vi.fn(impl));

      renderAt('/');

      expect(await screen.findByText('Backend unreachable')).toBeTruthy();
      expect(screen.queryByText(/version/i)).toBeNull();
    },
  );
});

describe('update library', () => {
  const idle = { waiting: 0, running: 0, done: 0, failed: 0 };

  /** Answers each status request with the next item; the last one repeats. */
  function stubApi(
    statuses: (IndexingStatus | 'error')[],
    requests: number[] = [],
  ): { asked: () => number } {
    let asked = 0;
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string, init?: RequestInit) => {
        if (url !== '/api/indexing') {
          return Promise.resolve(new Response('[]'));
        }
        if (init?.method === 'POST') {
          return Promise.resolve(
            new Response(null, { status: requests.shift() }),
          );
        }
        const status = statuses[Math.min(asked, statuses.length - 1)];
        asked += 1;
        return status === 'error'
          ? Promise.reject(new TypeError('Failed to fetch'))
          : Promise.resolve(new Response(JSON.stringify(status)));
      }),
    );
    return { asked: () => asked };
  }

  const nextPoll = () => act(() => vi.advanceTimersByTimeAsync(2000));

  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('follows the work until the queue is empty, also after a failed request', async () => {
    const api = stubApi([
      { ...idle, waiting: 220 },
      { waiting: 14980, running: 2, done: 15, failed: 3 },
      'error',
      { ...idle, done: 340, failed: 3 },
    ]);
    renderAt('/');

    await screen.findByText('0 done · 220 waiting');
    const bar = screen.getByRole('progressbar') as HTMLProgressElement;
    expect(bar.value).toBe(0);

    await nextPoll();
    const line = screen.getByText(/15 done/);
    expect(line.textContent).toBe('15 done · 14,982 waiting · 3 failed');
    expect([bar.value, bar.max]).toEqual([18, 15000]);

    await nextPoll();
    expect(api.asked()).toBe(3);
    expect(screen.getByText(/15 done/)).toBeTruthy();

    await nextPoll();
    expect(screen.getByText('Queue empty')).toBeTruthy();
    expect(screen.getByText(/340 done/).textContent).toBe(
      '340 done · 3 failed',
    );
    expect(screen.queryByRole('progressbar')).toBeNull();

    await nextPoll();
    expect(api.asked()).toBe(4);
  });

  it('shows a request that failed, and follows the work of the next one', async () => {
    stubApi([idle, { ...idle, waiting: 1 }], [500, 202]);
    renderAt('/');
    await screen.findByText('0 done');

    const button = screen.getByRole('button', { name: 'Update library' });
    fireEvent.click(button);
    await screen.findByText('Could not start the update.');

    fireEvent.click(button);
    await screen.findByText('0 done · 1 waiting');
    expect(screen.queryByRole('alert')).toBeNull();
  });
});
