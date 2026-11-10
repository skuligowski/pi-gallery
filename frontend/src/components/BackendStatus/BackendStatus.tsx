import { useEffect, useState } from "react";
import { getHealth, type HealthResult } from "../../api/client";
import styles from "./BackendStatus.module.less";

export function BackendStatus(): React.JSX.Element {
  const [health, setHealth] = useState<HealthResult | null>(null);

  useEffect(() => {
    let current = true;
    getHealth().then((result) => {
      if (current) {
        setHealth(result);
      }
    });
    return () => {
      current = false;
    };
  }, []);

  if (health === null) {
    return <p className={styles.status}>Checking backend…</p>;
  }
  if (health.kind === "ok") {
    return (
      <p className={`${styles.status} ${styles.ok}`}>
        Backend connected (version {health.version})
      </p>
    );
  }
  return (
    <p className={`${styles.status} ${styles.error}`}>Backend unreachable</p>
  );
}
