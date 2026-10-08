import { Alert, Badge, Button, Group, Paper, Stack, Text, UnstyledButton } from '@mantine/core';
import dayjs from 'dayjs';

import type { Schemas } from '../api/client';
import { useSlot } from '../api/queries';
import { formatTimeRange } from '../calendar/dates';
import { useSlotLabels } from '../calendar/slotLabels';

/** Слоты, которые изменение расписания не тронуло, а оператор должен разобрать сам:
 * оставленные слоты с записями завершённого правила и слоты в периоде нового
 * исключения (ADR-0030, ADR-0053). */
export interface Review {
  title: string;
  note: string;
  slots: Schemas['SlotSummaryOut'][];
}

interface ReviewPanelProps {
  review: Review;
  onOpenSlot: (slotId: string) => void;
  onClose: () => void;
}

/** Остаётся на экране, пока оператор не закроет: слоты открываются в панели слота по
 * одному, отменённые отмечаются. */
export function ReviewPanel({ review, onOpenSlot, onClose }: ReviewPanelProps) {
  return (
    <Alert color="orange" title={review.title} withCloseButton onClose={onClose}>
      <Stack gap="xs">
        <Text size="sm">{review.note}</Text>
        {review.slots.map((slot) => (
          <ReviewRow key={slot.id} slot={slot} onOpen={() => onOpenSlot(slot.id)} />
        ))}
        <Group justify="flex-end">
          <Button variant="subtle" color="gray" size="xs" onClick={onClose}>
            Готово
          </Button>
        </Group>
      </Stack>
    </Alert>
  );
}

function ReviewRow({ slot, onOpen }: { slot: Schemas['SlotSummaryOut']; onOpen: () => void }) {
  const labels = useSlotLabels()(slot);
  // Статус — из свежих данных слота: оператор отменяет слоты из этого списка.
  const { data: current } = useSlot(slot.id);
  const cancelled = (current?.status ?? slot.status) === 'cancelled';
  return (
    <UnstyledButton onClick={onOpen}>
      <Paper withBorder p="xs">
        <Group justify="space-between" wrap="nowrap">
          <div>
            <Text size="sm" fw={500}>
              {dayjs(slot.starts_at).format('dd, D MMMM')} ·{' '}
              {formatTimeRange(slot.starts_at, slot.ends_at)} · {labels.service}
            </Text>
            <Text size="xs" c="dimmed">
              {labels.specialist} · {labels.room}
            </Text>
          </div>
          {cancelled ? (
            <Badge color="gray">Отменён</Badge>
          ) : (
            <Badge color={slot.occupied > 0 ? 'orange' : 'gray'} variant="light">
              Записей: {slot.occupied}
            </Badge>
          )}
        </Group>
      </Paper>
    </UnstyledButton>
  );
}
