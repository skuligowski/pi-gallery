import type { components } from './schema';

export type Health = components['schemas']['Health'];
export type Drive = components['schemas']['Drive'];
export type Directory = components['schemas']['Directory'];
export type MediaFile = components['schemas']['MediaFile'];
export type IndexingStatus = components['schemas']['IndexingStatus'];

export interface CallApiOptions {
  signal?: AbortSignal;
}

/** 4xx: the server refused the request. The page decides what to show. */
export class BusinessError extends Error {
  readonly status: number;

  constructor(status: number) {
    super(`API answered ${status}`);
    this.status = status;
  }
}

/** The server failed (5xx), cannot be reached or sent an unreadable answer. */
export class SystemError extends Error {}

export function getHealth(options?: CallApiOptions): Promise<Health> {
  return callApi('/api/health', options);
}

export function getDrives(options?: CallApiOptions): Promise<Drive[]> {
  return callApi('/api/drives', options);
}

export function getDirectory(
  directoryId: string,
  options?: CallApiOptions,
): Promise<Directory> {
  return callApi(
    `/api/directories/${encodeURIComponent(directoryId)}`,
    options,
  );
}

export function getIndexing(options?: CallApiOptions): Promise<IndexingStatus> {
  return callApi('/api/indexing', options);
}

/** Asks for a scan of every drive; does not wait for it. */
export function requestIndexing(options?: CallApiOptions): Promise<void> {
  return callApi('/api/indexing', options, 'POST');
}

/** Throws only `BusinessError` and `SystemError`. */
async function callApi<T>(
  url: string,
  options?: CallApiOptions,
  method = 'GET',
): Promise<T> {
  try {
    const response = await fetch(url, { method, signal: options?.signal });
    if (response.status === 202) {
      // Accepted work has no answer to read.
      return undefined as T;
    }
    if (response.ok) {
      return (await response.json()) as T;
    }
    if (response.status < 500) {
      throw new BusinessError(response.status);
    }
    throw new Error(`API answered ${response.status}`);
  } catch (error) {
    if (error instanceof BusinessError) {
      throw error;
    }
    throw new SystemError('Cannot reach the API', { cause: error });
  }
}
