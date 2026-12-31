import type { MediaFile } from './api/client';
import { sortByName } from './sortByName';

/** Oldest first; files with the same date stay in name order. */
export function sortByDateTaken(files: MediaFile[]): MediaFile[] {
  return sortByName(files).sort(
    (a, b) => Date.parse(a.takenAt) - Date.parse(b.takenAt),
  );
}
