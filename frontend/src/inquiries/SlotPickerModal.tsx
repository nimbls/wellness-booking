import { ActionIcon, Group, Loader, Modal, Select, Stack, Text } from '@mantine/core';
import { useMediaQuery } from '@mantine/hooks';
import { IconChevronLeft, IconChevronRight } from '@tabler/icons-react';
import dayjs from 'dayjs';
import { useState } from 'react';

import type { Schemas } from '../api/client';
import { type SlotFilters, useCatalog, useSlots } from '../api/queries';
import { dayKey } from '../calendar/dates';
import { SlotFiltersBar } from '../calendar/SlotFiltersBar';
import { SlotRow } from '../calendar/SlotRow';
import { useNow } from '../calendar/useNow';
import { MOBILE_QUERY } from '../layout/AppLayout';

type Slot = Schemas['SlotSummaryOut'];

const WINDOW_DAYS = 7;

interface SlotPickerModalProps {
  inquiry: Schemas['InquiryOut'];
  opened: boolean;
  onPick: (slot: Slot) => void;
  onClose: () => void;
}

/** Подбор занятия под заявку: неделя вперёд, фильтры — из пожеланий заявки. Только
 * активные, ещё не начавшиеся слоты со свободными местами (`rules.md`, «Брони»); запись
 * задним числом — из календаря. */
export function SlotPickerModal({ inquiry, opened, onPick, onClose }: SlotPickerModalProps) {
  const isMobile = useMediaQuery(MOBILE_QUERY) ?? false;
  const now = useNow();
  const today = dayjs(now).startOf('day');
  const [from, setFrom] = useState(today);
  const [filters, setFilters] = useState<SlotFilters>({
    roomId: inquiry.room_id,
    specialistId: inquiry.specialist_id,
  });
  const [serviceId, setServiceId] = useState<string | null>(inquiry.service_id);
  const { data: catalog } = useCatalog();
  const to = from.add(WINDOW_DAYS - 1, 'day');
  const { data: slots, isPending } = useSlots(dayKey(from), dayKey(to), filters);

  const open = (slots ?? []).filter(
    (slot) =>
      slot.status === 'active' &&
      Date.parse(slot.starts_at) > now &&
      slot.occupied < slot.capacity &&
      (serviceId === null || slot.service_id === serviceId),
  );
  const byDay = new Map<string, Slot[]>();
  for (const slot of open) {
    const key = dayKey(slot.starts_at);
    byDay.set(key, [...(byDay.get(key) ?? []), slot]);
  }
  const services =
    catalog?.services.map((service) => ({ value: service.id, label: service.name })) ?? [];

  return (
    <Modal opened={opened} onClose={onClose} title="Выбор занятия" size="lg" fullScreen={isMobile}>
      <Stack>
        <Group justify="space-between" wrap="nowrap">
          <ActionIcon
            variant="subtle"
            aria-label="Раньше"
            disabled={!from.isAfter(today)}
            onClick={() => setFrom(from.subtract(WINDOW_DAYS, 'day'))}
          >
            <IconChevronLeft size={20} />
          </ActionIcon>
          <Text fw={600}>
            {from.format('D MMM')} – {to.format('D MMM')}
          </Text>
          <ActionIcon
            variant="subtle"
            aria-label="Позже"
            onClick={() => setFrom(from.add(WINDOW_DAYS, 'day'))}
          >
            <IconChevronRight size={20} />
          </ActionIcon>
        </Group>
        <Select
          placeholder="Все услуги"
          aria-label="Услуга"
          data={services}
          value={serviceId}
          onChange={setServiceId}
          clearable
        />
        <SlotFiltersBar filters={filters} onChange={setFilters} />
        {isPending && <Loader size="sm" />}
        {slots && open.length === 0 && (
          <Text c="dimmed">Свободных занятий нет — смените неделю или уберите фильтры</Text>
        )}
        {[...byDay].map(([day, daySlots]) => (
          <Stack key={day} gap="xs">
            <Text fw={600} tt="capitalize">
              {dayjs(day).format('dddd, D MMMM')}
            </Text>
            {daySlots.map((slot) => (
              <SlotRow key={slot.id} slot={slot} now={now} onOpen={() => onPick(slot)} />
            ))}
          </Stack>
        ))}
      </Stack>
    </Modal>
  );
}
