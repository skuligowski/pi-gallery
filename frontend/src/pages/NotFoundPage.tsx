import { Link } from 'react-router';
import { Page } from '../components/Page/Page';

export function NotFoundPage(): React.JSX.Element {
  return (
    <Page>
      <p>Page not found</p>
      <Link to="/">Go to the start page</Link>
    </Page>
  );
}
