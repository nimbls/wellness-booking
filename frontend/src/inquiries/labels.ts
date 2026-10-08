import { useMemo } from 'react';

import type { Schemas } from '../api/client';
import { useCatalog } from '../api/queries';

export const INQUIRY_STATUS: Record<Schemas['InquiryStatus'], { label: string; color: string }> = {
  new: { label: 'Новая', color: 'blue' },
  overdue: { label: 'Просрочена', color: 'red' },
  booked: { label: 'Записан', color: 'green' },
  rejected: { label: 'Отказ', color: 'gray' },
};

/** Заявки, которые ещё ждут записи или отказа. */
export const OPEN_INQUIRY_STATUSES: Schemas['InquiryStatus'][] = ['new', 'overdue'];

export function isOpenInquiry(inquiry: Schemas['InquiryOut']): boolean {
  return OPEN_INQUIRY_STATUSES.includes(inquiry.status);
}

export interface InquiryWish {
  label: string;
  value: string;
}

/** Выбранные в заявке услуга, специалист и зал — названиями из `GET /catalog`. Удалённые
 * после заявки так и подписаны: записать к ним уже нельзя (ADR-0053). */
export function useInquiryWishes(): (inquiry: Schemas['InquiryOut']) => InquiryWish[] {
  const { data: catalog } = useCatalog();
  return useMemo(() => {
    const services = new Map(catalog?.services.map((s) => [s.id, s.name]));
    const specialists = new Map(catalog?.specialists.map((s) => [s.id, s.full_name]));
    const rooms = new Map(catalog?.rooms.map((r) => [r.id, r.name]));
    return (inquiry) => {
      const wishes: InquiryWish[] = [];
      if (inquiry.service_id) {
        wishes.push({ label: 'Услуга', value: services.get(inquiry.service_id) ?? 'удалена' });
      }
      if (inquiry.specialist_id) {
        wishes.push({
          label: 'Специалист',
          value: specialists.get(inquiry.specialist_id) ?? 'удалён',
        });
      }
      if (inquiry.room_id) {
        wishes.push({ label: 'Зал', value: rooms.get(inquiry.room_id) ?? 'удалён' });
      }
      return wishes;
    };
  }, [catalog]);
}
