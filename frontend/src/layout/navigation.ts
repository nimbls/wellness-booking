import {
  IconAddressBook,
  IconBooks,
  IconCalendar,
  IconCalendarRepeat,
  IconInbox,
  IconMassage,
  IconVideo,
  type Icon,
} from '@tabler/icons-react';

import type { Schemas } from '../api/client';

export interface NavItem {
  to: string;
  label: string;
  icon: Icon;
  /** Число на значке пункта из `GET /alerts` (ADR-0049); 0 — значка нет. */
  badge?: (alerts: Schemas['AlertsOut']) => number;
  /** Красный значок: есть просроченное или требующее действия. */
  urgent?: (alerts: Schemas['AlertsOut']) => boolean;
  /** Пункт только для владельца (ADR-0064). */
  ownerOnly?: boolean;
}

export const NAV_ITEMS: NavItem[] = [
  {
    to: '/',
    label: 'Календарь',
    icon: IconCalendar,
    badge: (a) => a.needs_attention_bookings + a.unmarked_bookings,
    urgent: (a) => a.needs_attention_bookings > 0,
  },
  {
    to: '/inquiries',
    label: 'Заявки',
    icon: IconInbox,
    badge: (a) => a.new_inquiries + a.overdue_inquiries,
    urgent: (a) => a.overdue_inquiries > 0,
  },
  { to: '/clients', label: 'Клиенты', icon: IconAddressBook },
  { to: '/schedule', label: 'Расписание', icon: IconCalendarRepeat },
  { to: '/catalog', label: 'Специалисты и залы', icon: IconBooks },
  { to: '/services', label: 'Услуги', icon: IconMassage },
  { to: '/calls', label: 'Звонки', icon: IconVideo, ownerOnly: true },
];
