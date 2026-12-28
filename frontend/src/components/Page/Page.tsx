import styles from './Page.module.less';

interface Props {
  title?: string;
  children: React.ReactNode;
}

export function Page({
  title = 'pi-gallery',
  children,
}: Props): React.JSX.Element {
  return (
    <main className={styles.page}>
      <title>{title}</title>
      {children}
    </main>
  );
}
