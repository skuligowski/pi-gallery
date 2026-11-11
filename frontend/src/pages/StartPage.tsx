import { BackendStatus } from "../components/BackendStatus/BackendStatus";

export function StartPage(): React.JSX.Element {
  return (
    <main>
      <h1>pi-gallery</h1>
      <BackendStatus />
    </main>
  );
}
