import dayjs, { type Dayjs } from 'dayjs';
import 'dayjs/locale/ru';

dayjs.locale('ru');

// Пояс центра API не отдаёт: даты и время показываются в поясе браузера, оператор
// работает в городе центра. Дата дня — строка `YYYY-MM-DD`, как в параметрах `GET /slots`.
export const DATE_FORMAT = 'YYYY-MM-DD';

export function dayKey(value: Dayjs | string): string {
  return dayjs(value).format(DATE_FORMAT);
}

/** Понедельник недели, в которую входит дата. */
export function startOfWeek(date: Dayjs): Dayjs {
  return date.subtract((date.day() + 6) % 7, 'day').startOf('day');
}

/** Недели сетки месяца с понедельника, с днями соседних месяцев по краям. */
export function monthWeeks(month: Dayjs): Dayjs[][] {
  const first = startOfWeek(month.startOf('month'));
  const last = month.endOf('month');
  const weeks: Dayjs[][] = [];
  for (let start = first; !start.isAfter(last); start = start.add(1, 'week')) {
    weeks.push(Array.from({ length: 7 }, (_, index) => start.add(index, 'day')));
  }
  return weeks;
}

export function weekDays(date: Dayjs): Dayjs[] {
  const start = startOfWeek(date);
  return Array.from({ length: 7 }, (_, index) => start.add(index, 'day'));
}

export const WEEKDAY_NAMES = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];

export function formatTimeRange(startsAt: string, endsAt: string): string {
  return `${dayjs(startsAt).format('HH:mm')}–${dayjs(endsAt).format('HH:mm')}`;
}
