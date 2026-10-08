import {
  Alert,
  Badge,
  Button,
  Drawer,
  Group,
  Loader,
  Modal,
  Paper,
  Stack,
  Text,
  UnstyledButton,
} from '@mantine/core';
import { notifications } from '@mantine/notifications';
import dayjs from 'dayjs';
import { useState } from 'react';
import { useNavigate } from 'react-router';

import type { Schemas } from '../api/client';
import { useAnonymizeClient, useClient, useClientBookings } from '../api/queries';
import { dayKey, formatTimeRange } from '../calendar/dates';
import { useSlotLabels } from '../calendar/slotLabels';
import { BOOKING_STATUS } from '../calendar/status';
import { useNow } from '../calendar/useNow';
import { formatAmount } from '../format';
import { ClientDetails } from './ClientDetails';

type ClientBooking = Schemas['ClientBookingOut'];

interface ClientDrawerProps {
  clientId: string | null;
  isMobile: boolean;
  onClose: () => void;
}

/** Клиент: контакты и пометки, записи, обезличивание. */
export function ClientDrawer({ clientId, isMobile, onClose }: ClientDrawerProps) {
  const { data: client, isPending, error } = useClient(clientId);
  const [anonymizing, setAnonymizing] = useState(false);

  function close() {
    setAnonymizing(false);
    onClose();
  }

  return (
    <Drawer
      opened={clientId !== null}
      onClose={close}
      position={isMobile ? 'bottom' : 'right'}
      size={isMobile ? '85%' : 'md'}
      title="Клиент"
      // Escape закрывает только окно подтверждения поверх карточки.
      closeOnEscape={!anonymizing}
    >
      {isPending && clientId !== null && <Loader size="sm" />}
      {error && <Alert color="red">{error.message}</Alert>}
      {client && (
        <Stack>
          <ClientDetails client={client} />
          {client.anonymized_at && (
            // Обезличенного не записывают и не меняют (ADR-0016, ADR-0034).
            <Alert color="gray">
              Клиент обезличен {dayjs(client.anonymized_at).format('D MMMM YYYY')}. Записи и
              платежи сохранены.
            </Alert>
          )}
          <ClientBookings clientId={client.id} />
          {!client.anonymized_at && (
            <Button color="red" variant="subtle" onClick={() => setAnonymizing(true)}>
              Обезличить
            </Button>
          )}
        </Stack>
      )}
      {anonymizing && client && (
        <AnonymizeModal client={client} onClose={() => setAnonymizing(false)} />
      )}
    </Drawer>
  );
}

/** Записи клиента: предстоящие — ближайшая первой, затем прошедшие — последняя первой. */
function ClientBookings({ clientId }: { clientId: string }) {
  const { data: bookings, isPending, error } = useClientBookings(clientId);
  const now = useNow();

  if (isPending) {
    return <Loader size="sm" />;
  }
  if (error) {
    return <Alert color="red">{error.message}</Alert>;
  }
  if (bookings.length === 0) {
    return <Text c="dimmed">Записей нет</Text>;
  }

  // API отдаёт сначала самые поздние.
  const upcoming = bookings.filter((b) => Date.parse(b.slot.ends_at) > now).reverse();
  const past = bookings.filter((b) => Date.parse(b.slot.ends_at) <= now);

  return (
    <Stack gap="md">
      {upcoming.length > 0 && <BookingGroup title="Предстоящие" bookings={upcoming} />}
      {past.length > 0 && <BookingGroup title="История" bookings={past} />}
    </Stack>
  );
}

function BookingGroup({ title, bookings }: { title: string; bookings: ClientBooking[] }) {
  return (
    <Stack gap="xs">
      <Text fw={500}>
        {title}{' '}
        <Text span c="dimmed">
          {bookings.length}
        </Text>
      </Text>
      {bookings.map((booking) => (
        <BookingRow key={booking.id} booking={booking} />
      ))}
    </Stack>
  );
}

/** Запись клиента; нажатие открывает слот в календаре — там явка, оплаты и отмена. */
function BookingRow({ booking }: { booking: ClientBooking }) {
  const navigate = useNavigate();
  const labels = useSlotLabels()(booking.slot);
  const status = BOOKING_STATUS[booking.status];
  const slot = booking.slot;
  const startsAt = dayjs(slot.starts_at);
  // Год — только у записей не этого года.
  const dateFormat = startsAt.isSame(dayjs(), 'year') ? 'dd, D MMMM' : 'dd, D MMMM YYYY';

  function openInCalendar() {
    const date = slot.local_date ?? dayKey(slot.starts_at);
    navigate(`/?${new URLSearchParams({ date, slot: slot.id }).toString()}`);
  }

  return (
    <UnstyledButton onClick={openInCalendar} w="100%">
      <Paper
        withBorder
        p="xs"
        style={{ borderLeft: `4px solid var(--mantine-color-${status.color}-filled)` }}
      >
        <Group justify="space-between" wrap="nowrap" align="flex-start">
          <div style={{ minWidth: 0 }}>
            <Text size="sm" fw={500}>
              {startsAt.format(dateFormat)} · {formatTimeRange(slot.starts_at, slot.ends_at)}
            </Text>
            <Text size="sm" c="dimmed" truncate>
              {labels.service} · {labels.specialist} · {labels.room}
            </Text>
          </div>
          <Stack gap={4} align="flex-end" style={{ flexShrink: 0 }}>
            <Badge color={status.color} variant="light">
              {status.label}
            </Badge>
            <Text size="xs" c="dimmed" style={{ whiteSpace: 'nowrap' }}>
              {formatAmount(booking.total_amount)}
            </Text>
          </Stack>
        </Group>
      </Paper>
    </UnstyledButton>
  );
}

// Обезличивание необратимо (ADR-0016) — окно с подтверждением.
function AnonymizeModal({ client, onClose }: { client: Schemas['ClientOut']; onClose: () => void }) {
  const anonymize = useAnonymizeClient();

  function submit() {
    anonymize.mutate(client.id, {
      onSuccess: () => {
        notifications.show({ color: 'gray', message: 'Клиент обезличен' });
        onClose();
      },
    });
  }

  return (
    <Modal opened onClose={onClose} title="Обезличить клиента">
      <Stack>
        <Text size="sm">
          {client.full_name}, {client.phone}
        </Text>
        <Text size="sm">
          ФИО, телефон, почта, соцсети и пометки будут стёрты. Записи, посещения и платежи
          останутся. Клиент перестанет находиться в поиске, записать его будет нельзя.
        </Text>
        <Text size="sm" c="red">
          Отменить обезличивание нельзя.
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>
            Отмена
          </Button>
          <Button color="red" onClick={submit} loading={anonymize.isPending}>
            Обезличить
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
