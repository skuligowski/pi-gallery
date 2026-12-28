import { useEffect } from 'react';
import { getHealth } from '../../api/client';
import { useLoader } from '../../api/useLoader';
import styles from './BackendStatus.module.less';

export function BackendStatus(): React.JSX.Element {
  const { fetch: loadHealth, result: health, error } = useLoader(getHealth);

  useEffect(() => {
    loadHealth();
  }, [loadHealth]);

  if (error) {
    return (
      <p className={`${styles.status} ${styles.error}`}>Backend unreachable</p>
    );
  }
  if (!health) {
    return <p className={styles.status}>Checking backend…</p>;
  }
  return (
    <p className={`${styles.status} ${styles.ok}`}>
      Backend connected (version {health.version})
    </p>
  );
}
