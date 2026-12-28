interface Props {
  onRetry: () => void;
}

export function Unreachable({ onRetry }: Props): React.JSX.Element {
  return (
    <>
      <p>Cannot reach the gallery</p>
      <button type="button" onClick={onRetry}>
        Try again
      </button>
    </>
  );
}
