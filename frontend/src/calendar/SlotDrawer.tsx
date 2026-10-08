import { Badge, Drawer, Group, Stack, Text } from '@mantine/core';
import dayjs from 'dayjs';

import { useSlot } from '../api/queries';
import { formatTimeRange } from './dates';
import { SlotBookings } from './SlotBookings';
import { useSlotLabels } from './slotLabels';

interface SlotDrawerProps {
  slotId: string | null;
  now: number;
  isMobile: boolean;
  onClose: () => void;
}

/** Слот и записанные клиенты. Оплаты, отмены, цена и скидка — следующая часть каркаса
 * (`docs/status.md`). */
export function SlotDrawer({ slotId, now, isMobile, onClose }: SlotDrawerProps) {
  const { data: slot } = useSlot(slotId);
  const labelsOf = useSlotLabels();
  const labels = slot ? labelsOf(slot) : null;

  return (
    <Drawer
      opened={slotId !== null}
      onClose={onClose}
      position={isMobile ? 'bottom' : 'right'}
      size={isMobile ? '85%' : 'md'}
      title={labels?.service ?? 'Слот'}
    >
      {slot && labels && (
        <Stack>
          <div>
            <Text fw={600}>
              {dayjs(slot.starts_at).format('dd, D MMMM')} ·{' '}
              {formatTimeRange(slot.starts_at, slot.ends_at)}
            </Text>
            <Text size="sm" c="dimmed">
              {labels.specialist} · {labels.room}
            </Text>
          </div>
          <Group gap="xs">
            {slot.status === 'cancelled' && <Badge color="gray">Слот отменён</Badge>}
            <Badge color="gray" variant="outline">
              Мест: {slot.capacity}
            </Badge>
          </Group>
          {slotId && <SlotBookings slotId={slotId} now={now} />}
        </Stack>
      )}
    </Drawer>
  );
}
