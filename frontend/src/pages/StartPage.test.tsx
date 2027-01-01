// @vitest-environment jsdom
import { cleanup, fireEvent, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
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

describe('start indexing', () => {
  it('shows a failed request and lets the user try again', async () => {
    const answers = [500, 202];
    const request = vi.fn((url: string, init?: RequestInit) =>
      Promise.resolve(
        url === '/api/indexing' && init?.method === 'POST'
          ? new Response(null, { status: answers.shift() })
          : new Response('[]'),
      ),
    );
    vi.stubGlobal('fetch', request);
    renderAt('/');

    const button = await screen.findByRole('button', {
      name: 'Start indexing',
    });
    fireEvent.click(button);
    await screen.findByText('Could not request indexing. Try again.');
    fireEvent.click(button);

    await screen.findByText(/^Indexing requested\./);
    expect(screen.queryByText(/^Could not request/)).toBeNull();
    expect(answers).toEqual([]);
  });
});
