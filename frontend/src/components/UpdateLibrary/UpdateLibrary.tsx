import { useCallback, useEffect, useRef, useState } from 'react';
import {
  getIndexing,
  type IndexingStatus,
  requestIndexing,
} from '../../api/client';
import styles from './UpdateLibrary.module.less';

const POLL_MS = 2000;

/** What the Indexer is doing, and the button that gives it work. */
export function UpdateLibrary(): React.JSX.Element {
  const { status, follow } = useIndexingStatus();
  const [request, setRequest] = useState<'sending' | 'failed'>();

  async function update(): Promise<void> {
    setRequest('sending');
    try {
      await requestIndexing();
      setRequest(undefined);
      follow();
    } catch {
      setRequest('failed');
    }
  }

  return (
    <div className={styles.box}>
      <div className={styles.status}>
        {request === 'failed' ? (
          <div role="alert">
            <p>Could not start the update.</p>
            <p>Try again.</p>
          </div>
        ) : (
          status && <Status status={status} />
        )}
      </div>
      <button
        type="button"
        aria-label="Update library"
        disabled={request === 'sending'}
        onClick={update}
      >
        <span>Update library</span>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M20 12a8 8 0 1 1-2.5-5.8L20 8.5M20 3.5v5h-5" />
        </svg>
      </button>
    </div>
  );
}

function Status({ status }: { status: IndexingStatus }): React.JSX.Element {
  const { done, failed } = status;
  // The task in progress is not done yet, so it still counts as waiting.
  const waiting = status.waiting + status.running;
  const failures = failed > 0 && (
    <>
      {' · '}
      <span className={styles.failed}>{format(failed)} failed</span>
    </>
  );
  if (waiting === 0) {
    return (
      <>
        <p>Queue empty</p>
        <p className={styles.result}>
          {format(done)} done{failures}
        </p>
      </>
    );
  }
  return (
    <>
      <p>
        {format(done)} done · {format(waiting)} waiting{failures}
      </p>
      <progress
        aria-label="Update progress"
        value={done + failed}
        max={done + failed + waiting}
      />
    </>
  );
}

/** Loads the status now and after `follow`, then again while there is work. */
function useIndexingStatus(): {
  status?: IndexingStatus;
  follow: () => Promise<void>;
} {
  const [status, setStatus] = useState<IndexingStatus>();
  const following = useRef<AbortController>(null);

  const follow = useCallback(async (): Promise<void> => {
    following.current?.abort();
    const controller = new AbortController();
    const { signal } = controller;
    following.current = controller;
    while (!signal.aborted) {
      try {
        const next = await getIndexing({ signal });
        if (signal.aborted) {
          return;
        }
        setStatus(next);
        if (next.waiting + next.running === 0) {
          return;
        }
      } catch {
        // Keep the last numbers and ask again.
      }
      await new Promise((resolve) => setTimeout(resolve, POLL_MS));
    }
  }, []);

  useEffect(() => {
    follow();
    return () => following.current?.abort();
  }, [follow]);

  return { status, follow };
}

function format(count: number): string {
  return count.toLocaleString('en');
}
