import { Badge, Card, Group, Loader, Stack, Text, Title } from '@mantine/core';
import dayjs from 'dayjs';

import type { Schemas } from '../api/client';
import { type SlotFilters, useSlots } from '../api/queries';
import { dayKey, formatTimeRange } from './dates';
import { SlotBookings } from './SlotBookings';
import { useSlotLabels } from './slotLabels';

// Ближайшее занятие ищется на неделю вперёд: дальше оно уже не «сейчас».
const LOOKAHEAD_DAYS = 7;

/** Идущие занятия и ближайшее, с бронями и отметкой явки (ADR-0049). */
export function NowBlock({ filters, now }: { filters: SlotFilters; now: number }) {
  const today = dayjs(now);
  const { data: slots, isPending } = useSlots(
    dayKey(today),
    dayKey(today.add(LOOKAHEAD_DAYS, 'day')),
    filters,
  );

  const active = (slots ?? []).filter((slot) => slot.status === 'active');
  const ongoing = active.filter(
    (slot) => Date.parse(slot.starts_at) <= now && now < Date.parse(slot.ends_at),
  );
  const next = active.find((slot) => Date.parse(slot.starts_at) > now);

  return (
    <Stack gap="sm">
      <Title order={3}>Сейчас</Title>
      {isPending && <Loader size="sm" />}
      {!isPending && ongoing.length === 0 && !next && (
        <Text c="dimmed">Занятий в ближайшую неделю нет</Text>
      )}
      {/* Без этой строки карточку следующего занятия легко принять за идущее. */}
      {!isPending && ongoing.length === 0 && next && (
        <Text c="dimmed">Сейчас занятий нет. Следующее:</Text>
      )}
      {ongoing.map((slot) => (
        <NowSlot key={slot.id} slot={slot} now={now} badge="Идёт" ongoing />
      ))}
      {next && <NowSlot slot={next} now={now} badge={nextLabel(next.starts_at, now)} />}
    </Stack>
  );
}

function nextLabel(startsAt: string, now: number): string {
  const start = dayjs(startsAt);
  const minutes = start.diff(now, 'minute');
  if (minutes < 60) {
    return `Через ${Math.max(minutes, 1)} мин`;
  }
  return start.isSame(now, 'day') ? 'Следующее' : start.format('dd, D MMMM');
}

interface NowSlotProps {
  slot: Schemas['SlotSummaryOut'];
  now: number;
  badge: string;
  ongoing?: boolean;
}

function NowSlot({ slot, now, badge, ongoing = false }: NowSlotProps) {
  const labels = useSlotLabels()(slot);
  return (
    <Card withBorder>
      <Group justify="space-between" align="flex-start" wrap="nowrap" mb="sm">
        <div style={{ minWidth: 0 }}>
          <Text fw={600}>
            {formatTimeRange(slot.starts_at, slot.ends_at)} · {labels.service}
          </Text>
          <Text size="sm" c="dimmed">
            {labels.specialist} · {labels.room}
          </Text>
        </div>
        <Stack gap={4} align="flex-end">
          <Badge color={ongoing ? 'teal' : 'blue'}>{badge}</Badge>
          <Text size="sm" c="dimmed" style={{ whiteSpace: 'nowrap' }}>
            Занято {slot.occupied} из {slot.capacity}
          </Text>
        </Stack>
      </Group>
      <SlotBookings slotId={slot.id} now={now} />
    </Card>
  );
}
