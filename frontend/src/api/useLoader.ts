import { useCallback, useEffect, useRef, useState } from 'react';
import type { BusinessError, CallApiOptions, SystemError } from './client';

interface LoaderState<T> {
  result?: T;
  loading: boolean;
  error?: BusinessError | SystemError;
}

/**
 * Lets a component start a client function with `fetch` and follow its state.
 * `result` and `error` always belong to the latest call. `fetch` never throws.
 */
export function useLoader<Args extends unknown[], T>(
  call: (...args: [...Args, CallApiOptions]) => Promise<T>,
): LoaderState<T> & { fetch: (...args: Args) => Promise<void> } {
  const [state, setState] = useState<LoaderState<T>>({ loading: false });
  const running = useRef<AbortController>(null);

  const fetch = useCallback(
    async (...args: Args): Promise<void> => {
      running.current?.abort();
      const controller = new AbortController();
      running.current = controller;
      setState({ loading: true });
      let next: LoaderState<T>;
      try {
        const result = await call(...args, { signal: controller.signal });
        next = { loading: false, result };
      } catch (error) {
        next = { loading: false, error: error as BusinessError | SystemError };
      }
      // An old answer must not replace the page the user has moved on to.
      if (!controller.signal.aborted) {
        setState(next);
      }
    },
    [call],
  );

  useEffect(() => () => running.current?.abort(), []);

  return { ...state, fetch };
}
