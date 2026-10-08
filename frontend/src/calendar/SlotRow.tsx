import { Badge, Group, Paper, Text, UnstyledButton } from '@mantine/core';

import type { Schemas } from '../api/client';
import { formatTimeRange } from './dates';
import { useSlotLabels } from './slotLabels';
import { SLOT_STATE, slotState } from './status';

interface SlotRowProps {
  slot: Schemas['SlotSummaryOut'];
  now: number;
  onOpen: (slotId: string) => void;
}

/** Слот в списке дня: время, услуга, специалист, зал, занятость; цвет — по состоянию. */
export function SlotRow({ slot, now, onOpen }: SlotRowProps) {
  const labels = useSlotLabels()(slot);
  const state = slotState(slot, now);
  const { label, color } = SLOT_STATE[state];
  const dimmed = state === 'past' || state === 'cancelled';

  return (
    <UnstyledButton onClick={() => onOpen(slot.id)} w="100%">
      <Paper
        withBorder
        p="sm"
        style={{
          borderLeft: `4px solid var(--mantine-color-${color}-filled)`,
          opacity: dimmed ? 0.65 : 1,
        }}
      >
        <Group justify="space-between" wrap="nowrap" align="flex-start">
          <div style={{ minWidth: 0 }}>
            <Text fw={600} td={slot.status === 'cancelled' ? 'line-through' : undefined}>
              {formatTimeRange(slot.starts_at, slot.ends_at)} · {labels.service}
            </Text>
            <Text size="sm" c="dimmed" truncate>
              {labels.specialist} · {labels.room}
            </Text>
          </div>
          <Group gap={4} wrap="nowrap">
            {label && (
              <Badge color={color} variant="light">
                {label}
              </Badge>
            )}
            <Badge color="gray" variant="outline">
              {slot.occupied}/{slot.capacity}
            </Badge>
          </Group>
        </Group>
      </Paper>
    </UnstyledButton>
  );
}
