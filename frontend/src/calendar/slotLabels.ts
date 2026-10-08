import { useMemo } from 'react';

import type { Schemas } from '../api/client';
import { useCatalogWithDeleted } from '../api/queries';

export interface SlotLabels {
  service: string;
  specialist: string;
  room: string;
}

/** Названия услуги, специалиста и зала слота из `GET /catalog`, вместе с удалёнными:
 * прошлые слоты ссылаются и на них (ADR-0053). */
export function useSlotLabels(): (slot: Schemas['SlotOut']) => SlotLabels {
  const { data: catalog } = useCatalogWithDeleted();
  return useMemo(() => {
    const services = new Map(catalog?.services.map((s) => [s.id, s.name]));
    const specialists = new Map(catalog?.specialists.map((s) => [s.id, s.full_name]));
    const rooms = new Map(catalog?.rooms.map((r) => [r.id, r.name]));
    return (slot) => ({
      service: services.get(slot.service_id) ?? '…',
      specialist: specialists.get(slot.specialist_id) ?? '…',
      room: rooms.get(slot.room_id) ?? '…',
    });
  }, [catalog]);
}
