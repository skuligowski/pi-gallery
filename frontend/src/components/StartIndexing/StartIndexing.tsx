import { useState } from 'react';
import { requestIndexing } from '../../api/client';
import styles from './StartIndexing.module.less';

export function StartIndexing(): React.JSX.Element {
  const [state, setState] = useState<
    'idle' | 'sending' | 'requested' | 'failed'
  >('idle');

  async function start(): Promise<void> {
    setState('sending');
    try {
      await requestIndexing();
      setState('requested');
    } catch {
      setState('failed');
    }
  }

  return (
    <div className={styles.indexing}>
      <button type="button" disabled={state === 'sending'} onClick={start}>
        Start indexing
      </button>
      <p
        role="status"
        className={state === 'failed' ? styles.error : undefined}
      >
        {state === 'requested' &&
          'Indexing requested. New thumbnails appear as they are ready.'}
        {state === 'failed' && 'Could not request indexing. Try again.'}
      </p>
    </div>
  );
}
