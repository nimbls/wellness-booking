import type { Schemas } from '../api/client';

type BookingStatus = Schemas['BookingStatus'];

export const BOOKING_STATUS: Record<BookingStatus, { label: string; color: string }> = {
  active: { label: 'Записан', color: 'blue' },
  needs_attention: { label: 'Слот отменён', color: 'red' },
  cancelled_by_client: { label: 'Отменил', color: 'gray' },
  completed: { label: 'Пришёл', color: 'green' },
  no_show: { label: 'Не пришёл', color: 'orange' },
};

/** Явку отмечают у брони, которая ещё не закрыта (`lifecycle.md`). */
export function canMarkAttendance(status: BookingStatus): boolean {
  return status === 'active' || status === 'needs_attention';
}

type SlotSummary = Schemas['SlotSummaryOut'];

export type SlotState = 'cancelled' | 'attention' | 'unmarked' | 'past' | 'now' | 'future';

/** Состояние слота для цвета в списке: прошедшее — по итогам отметок (ADR-0049). */
export function slotState(slot: SlotSummary, now: number): SlotState {
  if (slot.needs_attention > 0) {
    return 'attention';
  }
  if (slot.status === 'cancelled') {
    return 'cancelled';
  }
  if (slot.unmarked > 0) {
    return 'unmarked';
  }
  if (Date.parse(slot.ends_at) <= now) {
    return 'past';
  }
  return Date.parse(slot.starts_at) <= now ? 'now' : 'future';
}

export const SLOT_STATE: Record<SlotState, { label: string | null; color: string }> = {
  attention: { label: 'Нужно действие', color: 'red' },
  cancelled: { label: 'Отменён', color: 'gray' },
  unmarked: { label: 'Явка не отмечена', color: 'orange' },
  past: { label: null, color: 'green' },
  now: { label: 'Идёт', color: 'teal' },
  future: { label: null, color: 'blue' },
};
