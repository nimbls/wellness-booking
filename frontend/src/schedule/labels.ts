import dayjs from 'dayjs';

import type { Schemas } from '../api/client';

/** `weekday` правила: 0 — понедельник … 6 — воскресенье (`ScheduleRuleIn`). */
export const WEEKDAY_TITLES = [
  'Понедельник',
  'Вторник',
  'Среда',
  'Четверг',
  'Пятница',
  'Суббота',
  'Воскресенье',
];

/** Время правила — местное время центра `HH:MM:SS` (ADR-0029); секунды не показываются. */
export function formatTime(value: string): string {
  return value.slice(0, 5);
}

/** Дата без года, если она в текущем году. */
export function formatDate(value: string): string {
  const date = dayjs(value);
  return date.format(date.year() === dayjs().year() ? 'D MMMM' : 'D MMMM YYYY');
}

export function formatPeriod(from: string, until: string | null): string {
  if (until === null) {
    return `с ${formatDate(from)}`;
  }
  return from === until ? formatDate(from) : `${formatDate(from)} – ${formatDate(until)}`;
}

/** Правило не действует с сегодняшней даты — завершено; ещё не начало действовать —
 * будущее. `today` — `YYYY-MM-DD`, строки дат сравниваются как даты. */
export function ruleState(
  rule: Schemas['ScheduleRuleOut'],
  today: string,
): 'active' | 'future' | 'ended' {
  if (rule.valid_until !== null && rule.valid_until < today) {
    return 'ended';
  }
  return rule.valid_from > today ? 'future' : 'active';
}
