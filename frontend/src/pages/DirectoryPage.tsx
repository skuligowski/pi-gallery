import { useEffect } from 'react';
import { Link, useLocation, useParams } from 'react-router';
import { BusinessError, type Directory, getDirectory } from '../api/client';
import { useLoader } from '../api/useLoader';
import { MediaTile } from '../components/MediaTile/MediaTile';
import { Page } from '../components/Page/Page';
import { Unreachable } from '../components/Unreachable';
import { sortByName } from '../sortByName';
import styles from './DirectoryPage.module.less';
import rows from './rows.module.less';

/** The part of a directory the path needs. Links pass it on, so the path shows before the data is there. */
export type DirectoryPath = Pick<Directory, 'name' | 'parents'>;

export function DirectoryPage(): React.JSX.Element {
  const { directoryId = '' } = useParams();
  const linkPath = useLocation().state as DirectoryPath | null;
  const {
    fetch: loadDirectory,
    result: directory,
    error,
  } = useLoader(getDirectory);

  useEffect(() => {
    loadDirectory(directoryId);
  }, [directoryId, loadDirectory]);

  if (error instanceof BusinessError) {
    return (
      <Page>
        <p>This directory is not available</p>
        <Link to="/">Go to the start page</Link>
      </Page>
    );
  }
  const path = directory ?? linkPath;
  return (
    <Page title={path?.name} wide>
      <PathNav path={path} />
      {!directory && !error && <p>Loading…</p>}
      {error && <Unreachable onRetry={() => loadDirectory(directoryId)} />}
      {directory && (
        <DirectoryContent directoryId={directoryId} directory={directory} />
      )}
    </Page>
  );
}

function PathNav({ path }: { path: DirectoryPath | null }): React.JSX.Element {
  return (
    <nav aria-label="Path">
      <ol className={styles.path}>
        <li>
          <Link to="/">Drives</Link>
        </li>
        {path?.parents.map((parent, index) => (
          <li key={parent.directoryId}>
            <Link
              to={`/library/${parent.directoryId}`}
              state={
                {
                  name: parent.name,
                  parents: path.parents.slice(0, index),
                } satisfies DirectoryPath
              }
            >
              {parent.name}
            </Link>
          </li>
        ))}
        {path && <li aria-current="page">{path.name}</li>}
      </ol>
    </nav>
  );
}

function DirectoryContent({
  directoryId,
  directory: { name, parents, directories, files },
}: {
  directoryId: string;
  directory: Directory;
}): React.JSX.Element {
  if (directories.length === 0 && files.length === 0) {
    return <p>No photos or videos here</p>;
  }
  return (
    <>
      {directories.length > 0 && (
        <ul className={rows.rows}>
          {sortByName(directories).map((directory) => (
            <li key={directory.directoryId}>
              <Link
                className={rows.row}
                to={`/library/${directory.directoryId}`}
                state={
                  {
                    name: directory.name,
                    parents: [...parents, { name, directoryId }],
                  } satisfies DirectoryPath
                }
              >
                <FolderIcon />
                <span className={rows.name}>{directory.name}</span>
                <span aria-hidden="true">›</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {files.length > 0 && (
        <ul className={styles.grid}>
          {sortByName(files).map((file) => (
            <li key={file.name}>
              <MediaTile file={file} />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function FolderIcon(): React.JSX.Element {
  return (
    <svg
      className={rows.icon}
      width="20"
      height="20"
      viewBox="0 0 20 20"
      fill="currentColor"
      aria-hidden="true"
    >
      <path d="M2 4h6l2 2h8v10H2z" />
    </svg>
  );
}
