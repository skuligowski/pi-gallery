import { useEffect, useRef, useState } from 'react';
import type { MediaFile } from '../../api/client';
import styles from './Viewer.module.less';

/** A play button over the picture of a video, then the video itself. */
export function VideoPlayer({ file }: { file: MediaFile }): React.JSX.Element {
  const [state, setState] = useState<'idle' | 'playing' | 'failed'>('idle');

  if (state === 'playing') {
    return <Player file={file} onFail={() => setState('failed')} />;
  }
  if (state === 'failed') {
    return (
      <p className={styles.failed} role="alert">
        This browser cannot play this video
      </p>
    );
  }
  return (
    <button
      type="button"
      className={`${styles.button} ${styles.play}`}
      aria-label="Play"
      onClick={() => setState('playing')}
    >
      <svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
        <path d="M6 3l11 7-11 7z" />
      </svg>
    </button>
  );
}

function Player({
  file,
  onFail,
}: {
  file: MediaFile;
  onFail: () => void;
}): React.JSX.Element {
  const video = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const player = video.current;
    if (!player) {
      return;
    }
    player.src = file.originalUrl;
    // When the browser refuses to start it, its controls still can.
    player.play().catch(() => {});
    return () => {
      // Removing the element alone may not stop the download.
      player.removeAttribute('src');
      player.load();
    };
  }, [file.originalUrl]);

  return (
    // biome-ignore lint/a11y/useMediaCaption: family videos have no captions
    <video
      ref={video}
      className={styles.video}
      aria-label={file.name}
      controls
      playsInline
      onError={onFail}
      onLoadedMetadata={({ currentTarget }) => {
        // Chrome plays only the sound of a video format it does not know.
        if (currentTarget.videoWidth === 0) {
          onFail();
        }
      }}
    />
  );
}
