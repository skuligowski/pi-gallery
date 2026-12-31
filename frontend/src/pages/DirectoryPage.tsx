import { memo, type RefObject, useEffect, useMemo, useRef } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router';
import {
  BusinessError,
  type Directory,
  getDirectory,
  type MediaFile,
} from '../api/client';
import { useLoader } from '../api/useLoader';
import { MediaTile } from '../components/MediaTile/MediaTile';
import { Page } from '../components/Page/Page';
import { Unreachable } from '../components/Unreachable';
import { Viewer } from '../components/Viewer/Viewer';
import { sortByDateTaken } from '../sortByDateTaken';
import { sortByName } from '../sortByName';
import styles from './DirectoryPage.module.less';
import rows from './rows.module.less';

/** The part of a directory the path needs. Links pass it on, so the path shows before the data is there. */
export type DirectoryPath = Pick<Directory, 'name' | 'parents'>;

/** Tells the viewer that the grid is one step back in the browser history. */
type ViewerState = DirectoryPath & { fromGrid: true };

const fileAddress = (directoryId: string, name: string) =>
  `/library/${directoryId}/${encodeURIComponent(name)}`;

/** The directory, with the viewer over it when the address also names a file. */
export function DirectoryPage(): React.JSX.Element {
  const { directoryId = '', name: openFile } = useParams();
  const linkPath = useLocation().state as DirectoryPath | ViewerState | null;
  const navigate = useNavigate();
  const grid = useRef<HTMLUListElement>(null);
  const lastFile = useRef<string>(undefined);
  const {
    fetch: loadDirectory,
    result: directory,
    error,
  } = useLoader(getDirectory);

  useEffect(() => {
    loadDirectory(directoryId);
  }, [directoryId, loadDirectory]);

  const files = useMemo(
    () => sortByDateTaken(directory?.files ?? []),
    [directory],
  );

  useEffect(() => {
    if (!openFile && lastFile.current) {
      const index = files.findIndex(({ name }) => name === lastFile.current);
      const tile = grid.current?.children[index]?.querySelector('a');
      tile?.scrollIntoView({ block: 'nearest' });
      tile?.focus({ preventScroll: true });
    }
    lastFile.current = openFile;
  }, [openFile, files]);

  const showFile = (name: string) =>
    navigate(fileAddress(directoryId, name), {
      replace: true,
      preventScrollReset: true,
      state: linkPath,
    });
  const closeViewer = () =>
    linkPath && 'fromGrid' in linkPath
      ? navigate(-1)
      : navigate(`/library/${directoryId}`, {
          replace: true,
          preventScrollReset: true,
        });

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
        <DirectoryContent
          directoryId={directoryId}
          directory={directory}
          files={files}
          grid={grid}
        />
      )}
      {directory && openFile && (
        <Viewer
          files={files}
          name={openFile}
          onShow={showFile}
          onClose={closeViewer}
        />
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

// Remembered, so swiping in the viewer does not render the whole grid again.
const DirectoryContent = memo(function DirectoryContent({
  directoryId,
  directory: { name, parents, directories },
  files,
  grid,
}: {
  directoryId: string;
  directory: Directory;
  files: MediaFile[];
  grid: RefObject<HTMLUListElement | null>;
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
        <ul ref={grid} className={styles.grid}>
          {files.map((file) => (
            <li key={file.name}>
              <Link
                to={fileAddress(directoryId, file.name)}
                state={{ name, parents, fromGrid: true } satisfies ViewerState}
                preventScrollReset
              >
                <MediaTile file={file} />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
});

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
