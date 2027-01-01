import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from 'react';
import type { MediaFile } from '../../api/client';
import { MediaTile } from '../MediaTile/MediaTile';
import { VideoPlayer } from './VideoPlayer';
import styles from './Viewer.module.less';

interface Props {
  files: MediaFile[];
  /** The file to show; it may be missing from `files`. */
  name: string;
  onShow: (name: string) => void;
  onClose: () => void;
}

/** Shows one file at a time over the whole screen. Swiping is sideways scrolling. */
export function Viewer({
  files,
  name,
  onShow,
  onClose,
}: Props): React.JSX.Element {
  const dialog = useRef<HTMLDialogElement>(null);
  const strip = useRef<HTMLUListElement>(null);
  const index = files.findIndex((file) => file.name === name);
  // Ahead of `index` until the page has rendered the new address.
  const position = useRef(index);

  const show = (next: number) => {
    const file = files[next];
    if (file && next !== position.current) {
      position.current = next;
      onShow(file.name);
    }
  };
  const scrollToPosition = useCallback(() => {
    if (strip.current) {
      strip.current.scrollLeft = position.current * strip.current.clientWidth;
    }
  }, []);
  const step = (by: 1 | -1) => {
    show(position.current + by);
    scrollToPosition();
  };

  useLayoutEffect(() => {
    dialog.current?.showModal();
    // Otherwise Safari puts a focus ring around the close button.
    dialog.current?.focus();
    scrollToPosition();
    // Turning the phone changes the width of every photo before it.
    window.addEventListener('resize', scrollToPosition);
    return () => window.removeEventListener('resize', scrollToPosition);
  }, [scrollToPosition]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const by = { ArrowLeft: -1, ArrowRight: 1 }[event.key] as 1 | -1;
      // With Alt or Command the arrows are the browser's Back and Forward.
      if (by && !event.altKey && !event.metaKey && !event.ctrlKey) {
        event.preventDefault();
        // Safari allows only a limited number of address changes in a short time.
        if (!event.repeat) {
          step(by);
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  });

  return (
    // Escape and the Android Back gesture close a dialog by themselves.
    <dialog
      ref={dialog}
      className={styles.viewer}
      aria-label={name}
      tabIndex={-1}
      onClose={onClose}
    >
      {index === -1 ? (
        <p className={styles.message}>This file is not available</p>
      ) : (
        <>
          <ul
            ref={strip}
            className={styles.strip}
            onScroll={({ currentTarget: { scrollLeft, clientWidth } }) =>
              show(Math.round(scrollLeft / clientWidth))
            }
          >
            {files.map((file, slide) => (
              <li
                key={file.name}
                aria-hidden={slide !== index}
                inert={slide !== index}
              >
                {Math.abs(slide - index) <= 1 && (
                  <>
                    <Slide file={file} />
                    {file.kind === 'video' && (
                      // The key stops the video when another file is shown.
                      <VideoPlayer
                        key={file.name === name ? 'shown' : 'hidden'}
                        file={file}
                      />
                    )}
                  </>
                )}
              </li>
            ))}
          </ul>
          <button
            type="button"
            className={`${styles.button} ${styles.previous}`}
            aria-label="Previous"
            disabled={index === 0}
            onClick={() => step(-1)}
          >
            ‹
          </button>
          <button
            type="button"
            className={`${styles.button} ${styles.next}`}
            aria-label="Next"
            disabled={index === files.length - 1}
            onClick={() => step(1)}
          >
            ›
          </button>
        </>
      )}
      <button
        type="button"
        className={`${styles.button} ${styles.close}`}
        aria-label="Close"
        onClick={() => dialog.current?.close()}
      >
        ✕
      </button>
    </dialog>
  );
}

function Slide({ file }: { file: MediaFile }): React.JSX.Element {
  const [state, setState] = useState<'loading' | 'ready' | 'failed'>('loading');

  if (!file.previewUrl || state === 'failed') {
    return (
      <div className={styles.tile}>
        <MediaTile file={file} />
      </div>
    );
  }
  return (
    // Not the thumbnail meanwhile: it is square, so the picture would change shape.
    <img
      className={`${styles.photo} ${state === 'loading' ? styles.loading : ''}`}
      src={file.previewUrl}
      alt={file.name}
      onLoad={() => setState('ready')}
      onError={() => setState('failed')}
    />
  );
}
