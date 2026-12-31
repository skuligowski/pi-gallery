import { useState } from 'react';
import type { MediaFile } from '../../api/client';
import styles from './MediaTile.module.less';

/** A square with the thumbnail, or with an icon and the name when there is none. */
export function MediaTile({ file }: { file: MediaFile }): React.JSX.Element {
  const [failed, setFailed] = useState(false);

  if (file.thumbnailUrl && !failed) {
    return (
      <div className={styles.picture}>
        <img
          className={styles.tile}
          // Must come before src, or Safari starts loading at once.
          loading="lazy"
          src={file.thumbnailUrl}
          alt={file.name}
          onError={() => setFailed(true)}
        />
        {file.kind === 'video' && <KindIcon kind="video" />}
      </div>
    );
  }
  return (
    <div className={`${styles.tile} ${styles.placeholder}`}>
      <KindIcon kind={file.kind} />
      <span className={styles.name}>{file.name}</span>
    </div>
  );
}

function KindIcon({ kind }: { kind: MediaFile['kind'] }): React.JSX.Element {
  return (
    <svg
      width="28"
      height="28"
      viewBox="0 0 20 20"
      fill="currentColor"
      role="img"
      aria-label={kind === 'photo' ? 'Photo' : 'Video'}
    >
      {kind === 'photo' ? (
        <path d="M2 3h16v14H2zM4 5v8l4-4 3 3 2-2 3 3V5z" fillRule="evenodd" />
      ) : (
        <path d="M5 3l12 7-12 7z" />
      )}
    </svg>
  );
}
