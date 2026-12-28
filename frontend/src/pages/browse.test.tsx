// @vitest-environment jsdom
import {
  act,
  cleanup,
  fireEvent,
  screen,
  waitFor,
  within,
} from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Directory, Drive } from '../api/client';
import { renderAt } from '../testing/renderAt';

const summer: Directory = {
  name: '07 Summer',
  parents: [
    { name: 'Sample Photos', directoryId: 'root' },
    { name: '2024', directoryId: 'y2024' },
  ],
  directories: [
    { name: '10', directoryId: 'd10' },
    { name: '2', directoryId: 'd2' },
  ],
  files: [
    { name: '1.mp4', kind: 'video', thumbnailUrl: null },
    { name: '0.jpg', kind: 'photo', thumbnailUrl: null },
  ],
};
const empty: Directory = {
  name: 'Empty',
  parents: [],
  directories: [],
  files: [],
};

/** Answers each address with a JSON body or a status; any other address gets a 404. */
function stubApi(answers: Record<string, unknown>): void {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => {
      const answer = answers[url] ?? 404;
      if (answer instanceof Promise) {
        return Response.json(await answer);
      }
      return typeof answer === 'number'
        ? new Response(null, { status: answer })
        : Response.json(answer);
    }),
  );
}

const rowTexts = () =>
  within(screen.getByRole('main'))
    .getAllByRole('listitem')
    .filter((row) => !row.closest('nav'))
    .map((row) => row.textContent);

const pathTexts = () =>
  within(screen.getByRole('navigation'))
    .getAllByRole('listitem')
    .map((part) => part.textContent);

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('start page', () => {
  it('lists drives by name and does not link an unavailable one', async () => {
    const drives: Drive[] = [
      { name: 'Photos 10', directoryId: 'a', available: true },
      { name: 'Photos 2', directoryId: 'b', available: false },
    ];
    stubApi({ '/api/drives': drives });
    renderAt('/');

    const link = await screen.findByRole('link', { name: 'Photos 10' });
    expect(link.getAttribute('href')).toBe('/library/a');
    expect(rowTexts()).toEqual(['Photos 2Unavailable', 'Photos 10›']);
    expect(screen.queryByRole('link', { name: /Photos 2/ })).toBeNull();
  });

  it("loads after 'Try again' once the server is back", async () => {
    stubApi({ '/api/drives': 500 });
    renderAt('/');
    const button = await screen.findByRole('button', { name: 'Try again' });
    expect(screen.getByText('Cannot reach the gallery')).toBeTruthy();

    stubApi({
      '/api/drives': [{ name: 'Photos', directoryId: 'a', available: true }],
      '/api/health': { status: 'ok', version: '1' },
    });
    fireEvent.click(button);

    expect(await screen.findByRole('link', { name: 'Photos' })).toBeTruthy();
    expect(await screen.findByText(/Backend connected/)).toBeTruthy();
  });
});

describe('directory page', () => {
  it('shows subdirectories before files, with numbers sorted by value', async () => {
    stubApi({ '/api/directories/summer': summer });
    renderAt('/library/summer');

    await screen.findByText('0.jpg');
    expect(rowTexts()).toEqual(['2›', '10›', '0.jpg', '1.mp4']);
    await waitFor(() => expect(document.title).toBe('07 Summer'));
  });

  it('shows a thumbnail as a picture, and an icon with the name without one', async () => {
    const thumbnailUrl = '/api/directories/x/files/a.jpg/thumbnail?v=1';
    stubApi({
      '/api/directories/x': {
        ...empty,
        files: [
          { name: 'a.jpg', kind: 'photo', thumbnailUrl },
          { name: 'b.heic', kind: 'photo', thumbnailUrl: null },
          { name: 'c.mp4', kind: 'video', thumbnailUrl: null },
        ],
      },
    });
    renderAt('/library/x');

    const picture = await screen.findByRole('img', { name: 'a.jpg' });
    expect(picture.getAttribute('src')).toBe(thumbnailUrl);
    expect(picture.getAttribute('loading')).toBe('lazy');
    expect(rowTexts()).toEqual(['', 'b.heic', 'c.mp4']);
    expect(screen.getByRole('img', { name: 'Photo' })).toBeTruthy();
    expect(screen.getByRole('img', { name: 'Video' })).toBeTruthy();

    fireEvent.error(picture);
    expect(rowTexts()).toEqual(['a.jpg', 'b.heic', 'c.mp4']);
  });

  it('links every parent in the path, in order', async () => {
    stubApi({ '/api/directories/summer': summer });
    renderAt('/library/summer');

    await screen.findByText('0.jpg');
    const path = within(screen.getByRole('navigation'));
    expect(
      path
        .getAllByRole('link')
        .map((link) => [link.textContent, link.getAttribute('href')]),
    ).toEqual([
      ['Drives', '/'],
      ['Sample Photos', '/library/root'],
      ['2024', '/library/y2024'],
    ]);
    expect(path.getAllByRole('listitem').at(-1)?.textContent).toBe('07 Summer');
  });

  it('says when a directory is empty', async () => {
    stubApi({ '/api/directories/empty': empty });
    renderAt('/library/empty');

    expect(await screen.findByText('No photos or videos here')).toBeTruthy();
  });

  it('says when a directory is not available and links to the start page', async () => {
    stubApi({});
    renderAt('/library/gone');

    expect(
      await screen.findByText('This directory is not available'),
    ).toBeTruthy();
    expect(screen.getByRole('link').getAttribute('href')).toBe('/');
  });

  it("loads after 'Try again' once the server can be reached", async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
    renderAt('/library/summer');
    const button = await screen.findByRole('button', { name: 'Try again' });
    expect(screen.getByText('Cannot reach the gallery')).toBeTruthy();

    stubApi({ '/api/directories/summer': summer });
    fireEvent.click(button);

    expect(await screen.findByText('0.jpg')).toBeTruthy();
  });

  it("opens a directory at once and shows 'Loading…' until its data is there", async () => {
    let answer: (directory: Directory) => void = () => {};
    const next = new Promise<Directory>((resolve) => {
      answer = resolve;
    });
    stubApi({ '/api/directories/summer': summer, '/api/directories/d2': next });
    const router = renderAt('/library/summer');

    fireEvent.click(await screen.findByRole('link', { name: '2' }));
    expect(await screen.findByText('Loading…')).toBeTruthy();
    expect(router.state.location.pathname).toBe('/library/d2');
    expect(pathTexts()).toEqual([
      'Drives',
      'Sample Photos',
      '2024',
      '07 Summer',
      '2',
    ]);
    expect(screen.queryByText('0.jpg')).toBeNull();

    answer(empty);
    expect(await screen.findByText('No photos or videos here')).toBeTruthy();
  });

  it('shows the shorter path at once when going up to a parent', async () => {
    stubApi({
      '/api/directories/summer': summer,
      '/api/directories/y2024': new Promise(() => {}),
    });
    renderAt('/library/summer');

    fireEvent.click(await screen.findByRole('link', { name: '2024' }));
    expect(await screen.findByText('Loading…')).toBeTruthy();
    expect(pathTexts()).toEqual(['Drives', 'Sample Photos', '2024']);
  });

  it('ignores a late answer for a directory the user has already left', async () => {
    let answer: (directory: Directory) => void = () => {};
    const late = new Promise<Directory>((resolve) => {
      answer = resolve;
    });
    stubApi({ '/api/directories/summer': summer, '/api/directories/d2': late });
    const router = renderAt('/library/summer');
    fireEvent.click(await screen.findByRole('link', { name: '2' }));
    await screen.findByText('Loading…');
    await act(() => router.navigate(-1));
    await screen.findByText('0.jpg');

    await act(async () => {
      answer(empty);
      await new Promise((resolve) => setTimeout(resolve, 20));
    });

    expect(screen.getByText('0.jpg')).toBeTruthy();
  });
});

it("shows 'Page not found' for an unknown address", async () => {
  renderAt('/nothing/here');

  expect(await screen.findByText('Page not found')).toBeTruthy();
  expect(screen.getByRole('link').getAttribute('href')).toBe('/');
});
