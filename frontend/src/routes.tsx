import { Outlet, type RouteObject, ScrollRestoration } from 'react-router';
import { DirectoryPage } from './pages/DirectoryPage';
import { NotFoundPage } from './pages/NotFoundPage';
import { StartPage } from './pages/StartPage';

export const routes: RouteObject[] = [
  {
    Component: () => (
      <>
        <Outlet />
        <ScrollRestoration />
      </>
    ),
    children: [
      { path: '/', Component: StartPage },
      { path: '/library/:directoryId/:name?', Component: DirectoryPage },
      { path: '*', Component: NotFoundPage },
    ],
  },
];
