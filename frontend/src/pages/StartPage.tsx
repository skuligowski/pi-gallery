import { useEffect } from 'react';
import { Link } from 'react-router';
import { type Drive, getDrives } from '../api/client';
import { useLoader } from '../api/useLoader';
import { BackendStatus } from '../components/BackendStatus/BackendStatus';
import { Page } from '../components/Page/Page';
import { StartIndexing } from '../components/StartIndexing/StartIndexing';
import { Unreachable } from '../components/Unreachable';
import { sortByName } from '../sortByName';
import type { DirectoryPath } from './DirectoryPage';
import styles from './rows.module.less';

export function StartPage(): React.JSX.Element {
  const { fetch: loadDrives, result: drives, error } = useLoader(getDrives);

  useEffect(() => {
    loadDrives();
  }, [loadDrives]);

  return (
    <Page>
      <h1>pi-gallery</h1>
      {!drives && !error && <p>Loading…</p>}
      {error && <Unreachable onRetry={loadDrives} />}
      {drives && <DriveList drives={drives} />}
      {drives && <StartIndexing />}
      {/* The key checks the connection again on every retry. */}
      <BackendStatus key={error ? 'failed' : 'ok'} />
    </Page>
  );
}

function DriveList({ drives }: { drives: Drive[] }): React.JSX.Element {
  return (
    <ul className={styles.rows}>
      {sortByName(drives).map((drive) => (
        <li key={drive.directoryId}>
          {drive.available ? (
            <Link
              className={styles.row}
              to={`/library/${drive.directoryId}`}
              state={{ name: drive.name, parents: [] } satisfies DirectoryPath}
            >
              <span className={styles.name}>{drive.name}</span>
              <span aria-hidden="true">›</span>
            </Link>
          ) : (
            <div className={`${styles.row} ${styles.muted}`}>
              <span className={styles.name}>{drive.name}</span>
              <span>Unavailable</span>
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}
