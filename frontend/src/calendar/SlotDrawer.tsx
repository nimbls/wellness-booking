import { Badge, Button, Drawer, Group, Modal, Stack, Text } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import dayjs from 'dayjs';
import { useState } from 'react';

import type { Schemas } from '../api/client';
import { useCancelSlot, useCatalogWithDeleted, useSlot } from '../api/queries';
import { BookSlotModal } from './BookSlotModal';
import { formatTimeRange } from './dates';
import { SlotBookings } from './SlotBookings';
import { useSlotLabels } from './slotLabels';

interface SlotDrawerProps {
  slotId: string | null;
  now: number;
  isMobile: boolean;
  onClose: () => void;
}

/** Слот, записанные клиенты, запись нового и отмена слота. Оплаты и отмены броней —
 * следующая часть каркаса (`docs/status.md`). */
export function SlotDrawer({ slotId, now, isMobile, onClose }: SlotDrawerProps) {
  const { data: slot } = useSlot(slotId);
  // С удалёнными: у прошлого слота услуга могла быть удалена, а цена записи нужна.
  const { data: catalog } = useCatalogWithDeleted();
  const labelsOf = useSlotLabels();
  const labels = slot ? labelsOf(slot) : null;
  const [booking, setBooking] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  // Места занимают брони `active` и `needs_attention` (`rules.md`, «Брони»).
  const occupied =
    slot?.bookings.filter((b) => b.status === 'active' || b.status === 'needs_attention')
      .length ?? 0;
  const servicePrice =
    catalog?.services.find((service) => service.id === slot?.service_id)?.price_amount ?? 0;

  function close() {
    setBooking(false);
    setCancelling(false);
    onClose();
  }

  return (
    <Drawer
      opened={slotId !== null}
      onClose={close}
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
              Занято {occupied} из {slot.capacity}
            </Badge>
          </Group>
          {/* На отменённый слот не записывают (ADR-0007). */}
          {slot.status === 'active' && (
            <Button onClick={() => setBooking(true)} disabled={occupied >= slot.capacity}>
              {occupied >= slot.capacity ? 'Мест нет' : 'Записать клиента'}
            </Button>
          )}
          {slotId && <SlotBookings slotId={slotId} now={now} />}
          {slot.status === 'active' && (
            <Button variant="subtle" color="red" onClick={() => setCancelling(true)}>
              Отменить слот
            </Button>
          )}
        </Stack>
      )}
      {booking && slot && (
        <BookSlotModal
          slotId={slot.id}
          servicePrice={servicePrice}
          started={Date.parse(slot.starts_at) <= now}
          onClose={() => setBooking(false)}
        />
      )}
      {cancelling && slot && <CancelSlotModal slot={slot} onClose={() => setCancelling(false)} />}
    </Drawer>
  );
}

// Отмена слота необратима (ADR-0007) — окно с подтверждением. Брони не отменяются, а
// уходят оператору на разбор.
function CancelSlotModal({ slot, onClose }: { slot: Schemas['SlotDetailsOut']; onClose: () => void }) {
  const cancel = useCancelSlot();
  const active = slot.bookings.filter((b) => b.status === 'active').length;

  function submit() {
    cancel.mutate(slot.id, {
      onSuccess: () => {
        notifications.show({ color: 'gray', message: 'Слот отменён' });
        onClose();
      },
    });
  }

  return (
    <Modal opened onClose={onClose} title="Отменить слот">
      <Stack>
        <Text size="sm">
          {dayjs(slot.starts_at).format('dd, D MMMM')} ·{' '}
          {formatTimeRange(slot.starts_at, slot.ends_at)}
        </Text>
        <Text size="sm">
          {active > 0
            ? `Записей: ${active}. Они не отменятся, а попадут в «Требует внимания» — клиентов нужно предупредить и разобрать записи.`
            : 'Записей нет.'}{' '}
          На отменённый слот записать нельзя.
        </Text>
        <Text size="sm" c="red">
          Вернуть слот нельзя.
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>
            Не отменять
          </Button>
          <Button color="red" onClick={submit} loading={cancel.isPending}>
            Отменить слот
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
