import { render } from '@testing-library/react';
import { createMemoryRouter } from 'react-router';
import { RouterProvider } from 'react-router/dom';
import { vi } from 'vitest';
import { routes } from '../routes';

/** Opens the app at an address, as a browser would. */
export function renderAt(
  address: string,
): ReturnType<typeof createMemoryRouter> {
  // jsdom has no scrolling.
  vi.stubGlobal('scrollTo', vi.fn());
  const router = createMemoryRouter(routes, { initialEntries: [address] });
  render(<RouterProvider router={router} />);
  return router;
}
