const collator = new Intl.Collator(undefined, { numeric: true });

export function sortByName<T extends { name: string }>(items: T[]): T[] {
  return [...items].sort((a, b) => collator.compare(a.name, b.name));
}
