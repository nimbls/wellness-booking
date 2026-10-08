import {
  Alert,
  Anchor,
  Badge,
  Button,
  Group,
  Loader,
  Modal,
  Stack,
  Text,
  Textarea,
} from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { useState } from 'react';

import type { Schemas } from '../api/client';
import { useMarkNoShow, useMarkVisit, useSlot } from '../api/queries';
import { formatAmount } from '../format';
import { BOOKING_STATUS, canMarkAttendance } from './status';

type Booking = Schemas['SlotBookingOut'];

// Брони, которые клиент отменил, места не занимают — в конце списка.
const STATUS_ORDER: Record<Schemas['BookingStatus'], number> = {
  needs_attention: 0,
  active: 1,
  completed: 2,
  no_show: 3,
  cancelled_by_client: 4,
};

/** Брони слота с отметкой явки. Отмечать можно с начала занятия: отметка необратима,
 * а промах по будущему слоту иначе легко сделать с телефона. */
export function SlotBookings({ slotId, now }: { slotId: string; now: number }) {
  const { data: slot, isPending, error } = useSlot(slotId);
  const [noShowFor, setNoShowFor] = useState<Booking | null>(null);

  if (isPending) {
    return <Loader size="sm" />;
  }
  if (error) {
    return <Alert color="red">{error.message}</Alert>;
  }

  const started = Date.parse(slot.starts_at) <= now;
  const bookings = [...slot.bookings].sort(
    (a, b) => STATUS_ORDER[a.status] - STATUS_ORDER[b.status],
  );

  if (bookings.length === 0) {
    return <Text c="dimmed">Записей нет</Text>;
  }

  return (
    <Stack gap="sm">
      {bookings.map((booking) => (
        <BookingRow
          key={booking.id}
          booking={booking}
          canMark={started && canMarkAttendance(booking.status)}
          onNoShow={() => setNoShowFor(booking)}
        />
      ))}
      <NoShowModal booking={noShowFor} onClose={() => setNoShowFor(null)} />
    </Stack>
  );
}

interface BookingRowProps {
  booking: Booking;
  canMark: boolean;
  onNoShow: () => void;
}

function BookingRow({ booking, canMark, onNoShow }: BookingRowProps) {
  const markVisit = useMarkVisit();
  const status = BOOKING_STATUS[booking.status];
  const client = booking.client;

  function visit() {
    markVisit.mutate(booking.id, {
      onSuccess: () => notifications.show({ color: 'green', message: 'Явка отмечена' }),
    });
  }

  return (
    <Stack gap={4}>
      <Group justify="space-between" wrap="nowrap" align="flex-start">
        <div>
          <Text fw={500}>{client?.full_name ?? 'Клиент не найден'}</Text>
          {client && (
            <Anchor href={`tel:${client.phone}`} size="sm">
              {client.phone}
            </Anchor>
          )}
        </div>
        <Stack gap={4} align="flex-end">
          <Badge color={booking.unmarked ? 'orange' : status.color} variant="light">
            {booking.unmarked ? 'Явка не отмечена' : status.label}
          </Badge>
          <Text size="sm" c="dimmed">
            {formatAmount(booking.total_amount)}
          </Text>
        </Stack>
      </Group>
      {canMark && (
        <Group gap="xs" grow>
          <Button size="xs" color="green" onClick={visit} loading={markVisit.isPending}>
            Пришёл
          </Button>
          <Button
            size="xs"
            color="orange"
            variant="light"
            onClick={onNoShow}
            disabled={markVisit.isPending}
          >
            Не пришёл
          </Button>
        </Group>
      )}
    </Stack>
  );
}

// Причина отказа обязательна (ADR-0005); окно с ней — и подтверждение необратимой отметки.
function NoShowModal({ booking, onClose }: { booking: Booking | null; onClose: () => void }) {
  const markNoShow = useMarkNoShow();
  const [reason, setReason] = useState('');

  function close() {
    setReason('');
    onClose();
  }

  function submit() {
    if (!booking) {
      return;
    }
    markNoShow.mutate(
      { bookingId: booking.id, reason: reason.trim() },
      {
        onSuccess: () => {
          notifications.show({ color: 'orange', message: 'Неявка отмечена' });
          close();
        },
      },
    );
  }

  return (
    <Modal opened={booking !== null} onClose={close} title="Клиент не пришёл">
      <Stack>
        <Text size="sm">{booking?.client?.full_name}</Text>
        <Textarea
          label="Причина"
          placeholder="Например: не дозвонились, не предупредил"
          value={reason}
          onChange={(event) => setReason(event.currentTarget.value)}
          maxLength={4000}
          autosize
          minRows={2}
          data-autofocus
        />
        <Group justify="flex-end">
          <Button variant="default" onClick={close}>
            Отмена
          </Button>
          <Button
            color="orange"
            onClick={submit}
            disabled={reason.trim() === ''}
            loading={markNoShow.isPending}
          >
            Отметить неявку
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
