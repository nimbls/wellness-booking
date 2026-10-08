/** Сравнение по названию для `sort`: по алфавиту, без учёта регистра. */
export function byName<T>(name: (item: T) => string): (a: T, b: T) => number {
  return (a, b) => name(a).localeCompare(name(b), 'ru', { sensitivity: 'base' });
}
