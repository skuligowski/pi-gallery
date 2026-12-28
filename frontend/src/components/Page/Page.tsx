import styles from './Page.module.less';

interface Props {
  title?: string;
  wide?: boolean;
  children: React.ReactNode;
}

export function Page({
  title = 'pi-gallery',
  wide = false,
  children,
}: Props): React.JSX.Element {
  return (
    <main className={`${styles.page} ${wide ? styles.wide : ''}`}>
      <title>{title}</title>
      {children}
    </main>
  );
}
