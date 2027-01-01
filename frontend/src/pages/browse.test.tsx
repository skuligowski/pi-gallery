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
import type { Directory, Drive, MediaFile } from '../api/client';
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
    {
      name: '1.mp4',
      kind: 'video',
      thumbnailUrl: null,
      previewUrl: null,
      originalUrl: '',
      takenAt: '2024-07-12T14:03:22',
    },
    {
      name: '0.jpg',
      kind: 'photo',
      thumbnailUrl: null,
      previewUrl: null,
      originalUrl: '',
      takenAt: '2024-07-12T14:03:22',
    },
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
  vi.unstubAllEnvs();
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

  it('shows files by date taken, oldest first, and by name when it is the same', async () => {
    vi.stubEnv('TZ', 'Europe/Warsaw');
    const file = (name: string, takenAt: string): MediaFile => ({
      ...(summer.files[0] as MediaFile),
      name,
      takenAt,
    });
    stubApi({
      '/api/directories/x': {
        ...empty,
        files: [
          file('a.jpg', '2024-07-12T14:05:00'),
          file('10.jpg', '2024-07-12T14:03:22'),
          // A file date in UTC: 14:04 in Warsaw.
          file('b.mp4', '2024-07-12T12:04:00Z'),
          file('2.jpg', '2024-07-12T14:03:22'),
          file('z.jpg', '2023-01-01T00:00:00'),
        ],
      },
    });
    renderAt('/library/x/b.mp4');

    const viewer = within(await screen.findByRole('dialog'));
    const order = ['z.jpg', '2.jpg', '10.jpg', 'b.mp4', 'a.jpg'];
    expect(rowTexts().slice(0, order.length)).toEqual(order);
    fireEvent.click(viewer.getByRole('button', { name: 'Next' }));
    await waitFor(() =>
      expect(screen.getByRole('dialog', { name: 'a.jpg' })).toBeTruthy(),
    );
  });

  it('shows a thumbnail as a picture, and an icon with the name without one', async () => {
    const thumbnailUrl = '/api/directories/x/files/a.jpg/thumbnail?v=1';
    stubApi({
      '/api/directories/x': {
        ...empty,
        files: [
          {
            name: 'a.jpg',
            kind: 'photo',
            thumbnailUrl,
            previewUrl: null,
            originalUrl: '',
            takenAt: '2024-07-12T14:03:22',
          },
          {
            name: 'b.heic',
            kind: 'photo',
            thumbnailUrl: null,
            previewUrl: null,
            originalUrl: '',
            takenAt: '2024-07-12T14:03:22',
          },
          {
            name: 'c.mp4',
            kind: 'video',
            thumbnailUrl: null,
            previewUrl: null,
            originalUrl: '',
            takenAt: '2024-07-12T14:03:22',
          },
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

  it('shows a play icon on the thumbnail of a video, and none on a photo', async () => {
    const file = (name: string, kind: MediaFile['kind']): MediaFile => ({
      name,
      kind,
      thumbnailUrl: `/api/directories/x/files/${name}/thumbnail?v=1`,
      previewUrl: null,
      originalUrl: '',
      takenAt: '2024-07-12T14:03:22',
    });
    stubApi({
      '/api/directories/x': {
        ...empty,
        files: [file('a.jpg', 'photo'), file('b.mov', 'video')],
      },
    });
    renderAt('/library/x');

    const video = await screen.findByRole('link', { name: /^b.mov/ });
    expect(within(video).getByRole('img', { name: 'b.mov' })).toBeTruthy();
    expect(screen.getAllByRole('img', { name: 'Video' })).toHaveLength(1);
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

describe('viewer', () => {
  const image = (name: string, kind: string) =>
    `/api/directories/x/files/${name}/${kind}?v=1`;
  const photo = (name: string): MediaFile => ({
    name,
    kind: 'photo',
    thumbnailUrl: image(name, 'thumbnail'),
    previewUrl: image(name, 'preview'),
    originalUrl: '',
    takenAt: '2024-07-12T14:03:22',
  });
  const clip: MediaFile = {
    name: '10.mp4',
    kind: 'video',
    thumbnailUrl: null,
    previewUrl: null,
    originalUrl: '/api/directories/x/files/10.mp4/original?v=1',
    takenAt: '2024-07-12T14:03:22',
  };
  const files = [clip, photo('2.jpg'), photo('1.jpg'), photo('50% #1?.jpg')];
  const open = (address: string) => {
    stubApi({ '/api/directories/x': { ...empty, files } });
    return renderAt(address);
  };
  const viewer = () => screen.findByRole('dialog');

  it('opens a photo from the grid and moves in grid order, up to both ends', async () => {
    const router = open('/library/x');
    fireEvent.click(await screen.findByRole('link', { name: '1.jpg' }));

    const dialog = within(await viewer());
    expect(dialog.getByRole('img', { name: '1.jpg' }).getAttribute('src')).toBe(
      image('1.jpg', 'preview'),
    );
    const at = () => decodeURIComponent(router.state.location.pathname);
    expect(at()).toBe('/library/x/1.jpg');

    fireEvent.keyDown(window, { key: 'ArrowLeft' });
    expect(at()).toBe('/library/x/1.jpg');
    fireEvent.click(dialog.getByRole('button', { name: 'Next' }));
    await dialog.findByRole('img', { name: '2.jpg' });
    fireEvent.keyDown(window, { key: 'ArrowRight' });
    expect(await dialog.findByText('10.mp4')).toBeTruthy();
    expect(dialog.getByRole('img', { name: 'Video' })).toBeTruthy();
    fireEvent.keyDown(window, { key: 'ArrowRight' });
    await dialog.findByRole('img', { name: '50% #1?.jpg' });
    fireEvent.keyDown(window, { key: 'ArrowRight' });
    expect(at()).toBe('/library/x/50% #1?.jpg');
    expect(fetch).toHaveBeenCalledTimes(1);
  });

  it('goes back to the grid with one step after moving, at the last file', async () => {
    const router = open('/library/x');
    fireEvent.click(await screen.findByRole('link', { name: '1.jpg' }));
    await viewer();
    fireEvent.keyDown(window, { key: 'ArrowRight' });
    await waitFor(() =>
      expect(router.state.location.pathname).toBe('/library/x/2.jpg'),
    );
    await act(() => router.navigate(-1));

    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    expect(router.state.location.pathname).toBe('/library/x');
    expect(document.activeElement).toBe(
      screen.getByRole('link', { name: '2.jpg' }),
    );
  });

  it('opens a copied address of a file with special characters and closes to its directory', async () => {
    const router = open(`/library/x/${encodeURIComponent('50% #1?.jpg')}`);
    const dialog = within(await viewer());
    expect(dialog.getByRole('img', { name: '50% #1?.jpg' })).toBeTruthy();

    fireEvent.click(dialog.getByRole('button', { name: 'Close' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    expect(router.state.location.pathname).toBe('/library/x');
  });

  it('shows only the preview, and the thumbnail if it fails', async () => {
    open('/library/x/1.jpg');
    const dialog = within(await viewer());
    const slide = dialog.getAllByRole('listitem')[0] as HTMLElement;
    const sources = () =>
      [...slide.querySelectorAll('img')].map((img) => img.getAttribute('src'));
    const [thumbnail, preview] = [
      image('1.jpg', 'thumbnail'),
      image('1.jpg', 'preview'),
    ];
    expect(sources()).toEqual([preview]);
    fireEvent.error(within(slide).getByRole('img', { name: '1.jpg' }));
    expect(sources()).toEqual([thumbnail]);
  });

  describe('with a video', () => {
    // jsdom cannot play videos.
    const play = vi.fn(async () => {});
    const load = vi.fn();
    const startVideo = async () => {
      HTMLMediaElement.prototype.play = play;
      HTMLMediaElement.prototype.load = load;
      open('/library/x/10.mp4');
      const dialog = within(await viewer());
      expect(dialog.queryByLabelText('10.mp4')).toBeNull();
      fireEvent.click(dialog.getByRole('button', { name: 'Play' }));
      const video = dialog.getByLabelText<HTMLVideoElement>('10.mp4');
      expect(video.getAttribute('src')).toBe(clip.originalUrl);
      expect(play).toHaveBeenCalled();
      return { dialog, video };
    };

    it('stops the video when another file is shown', async () => {
      const { dialog, video } = await startVideo();
      load.mockClear();
      fireEvent.keyDown(window, { key: 'ArrowLeft' });
      await dialog.findByRole('img', { name: '2.jpg' });

      expect(dialog.queryByLabelText('10.mp4')).toBeNull();
      expect(video.hasAttribute('src')).toBe(false);
      expect(load).toHaveBeenCalled();
      fireEvent.keyDown(window, { key: 'ArrowRight' });
      expect(await dialog.findByRole('button', { name: 'Play' })).toBeTruthy();
    });

    it.each([
      ['cannot be played', 'error'],
      ['has only sound', 'loadedMetadata'],
    ] as const)('says so when the video %s', async (_, event) => {
      const { dialog, video } = await startVideo();
      fireEvent[event](video); // its width is 0

      expect(
        dialog.getByText('This browser cannot play this video'),
      ).toBeTruthy();
      fireEvent.click(dialog.getByRole('button', { name: 'Next' }));
      await dialog.findByRole('img', { name: '50% #1?.jpg' });
    });

    it('keeps playing a video that has a picture', async () => {
      const { dialog, video } = await startVideo();
      Object.defineProperty(video, 'videoWidth', { value: 1920 });
      fireEvent.loadedMetadata(video);
      expect(dialog.getByLabelText('10.mp4')).toBe(video);
    });
  });

  it('says when the file is not available', async () => {
    open('/library/x/gone.jpg');
    expect(
      within(await viewer()).getByText('This file is not available'),
    ).toBeTruthy();
  });
});

it("shows 'Page not found' for an unknown address", async () => {
  renderAt('/nothing/here');

  expect(await screen.findByText('Page not found')).toBeTruthy();
  expect(screen.getByRole('link').getAttribute('href')).toBe('/');
});
