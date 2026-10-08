import {
  Alert,
  Anchor,
  Badge,
  Button,
  Drawer,
  Group,
  Loader,
  Modal,
  Paper,
  Stack,
  Text,
  Textarea,
} from '@mantine/core';
import { notifications } from '@mantine/notifications';
import dayjs from 'dayjs';
import { useState } from 'react';

import type { Schemas } from '../api/client';
import { useCatalog, useClient, useRejectInquiry } from '../api/queries';
import { BookSlotModal } from '../calendar/BookSlotModal';
import { formatTimeRange } from '../calendar/dates';
import { useSlotLabels } from '../calendar/slotLabels';
import { useNow } from '../calendar/useNow';
import { INQUIRY_STATUS, isOpenInquiry, useInquiryWishes } from './labels';
import { SlotPickerModal } from './SlotPickerModal';

type Inquiry = Schemas['InquiryEntryOut'];
type Slot = Schemas['SlotSummaryOut'];

interface InquiryDrawerProps {
  inquiry: Inquiry | null;
  isMobile: boolean;
  onClose: () => void;
}

/** Заявка: клиент, пожелания, запись на подобранное занятие или отказ (`lifecycle.md`).
 * Разобранная (`booked`, `rejected`) — только для просмотра. */
export function InquiryDrawer({ inquiry, isMobile, onClose }: InquiryDrawerProps) {
  const [step, setStep] = useState<'view' | 'pick' | 'reject'>('view');
  const [chosen, setChosen] = useState<Slot | null>(null);

  function close() {
    setStep('view');
    setChosen(null);
    onClose();
  }

  return (
    <Drawer
      opened={inquiry !== null}
      onClose={close}
      position={isMobile ? 'bottom' : 'right'}
      size={isMobile ? '85%' : 'md'}
      title="Заявка"
    >
      {inquiry && (
        <>
          <InquiryDetails inquiry={inquiry} />
          {isOpenInquiry(inquiry) && (
            <Group grow mt="lg">
              <Button onClick={() => setStep('pick')}>Записать</Button>
              <Button color="red" variant="light" onClick={() => setStep('reject')}>
                Отказать
              </Button>
            </Group>
          )}
          {/* Подбор остаётся смонтированным под записью: «Другое занятие» вернёт к той же
              неделе и фильтрам. */}
          {step === 'pick' && (
            <SlotPickerModal
              inquiry={inquiry}
              opened={chosen === null}
              onPick={setChosen}
              onClose={() => setStep('view')}
            />
          )}
          {step === 'pick' && chosen && (
            <BookInquiryModal
              inquiry={inquiry}
              slot={chosen}
              onBack={() => setChosen(null)}
              onBooked={close}
            />
          )}
          {step === 'reject' && (
            <RejectInquiryModal inquiry={inquiry} onClose={() => setStep('view')} onRejected={close} />
          )}
        </>
      )}
    </Drawer>
  );
}

function InquiryDetails({ inquiry }: { inquiry: Inquiry }) {
  const wishes = useInquiryWishes()(inquiry);
  const status = INQUIRY_STATUS[inquiry.status];

  return (
    <Stack>
      <Group justify="space-between">
        <Text size="sm" c="dimmed">
          Оставлена {dayjs(inquiry.created_at).format('D MMMM YYYY, HH:mm')}
        </Text>
        <Badge color={status.color} variant="light">
          {status.label}
        </Badge>
      </Group>
      {inquiry.client ? (
        <ClientDetails clientId={inquiry.client.id} />
      ) : (
        <Alert color="gray">Клиент удалён — записать можно только другого клиента.</Alert>
      )}
      {(wishes.length > 0 || inquiry.comment) && (
        <Stack gap={4}>
          <Text fw={500}>Пожелания</Text>
          {wishes.map((wish) => (
            <Text key={wish.label} size="sm">
              <Text span c="dimmed">
                {wish.label}:
              </Text>{' '}
              {wish.value}
            </Text>
          ))}
          {inquiry.comment && (
            <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>
              {inquiry.comment}
            </Text>
          )}
        </Stack>
      )}
    </Stack>
  );
}

/** Данные клиента из заявки: по ним оператор решает, куда записать. */
function ClientDetails({ clientId }: { clientId: string }) {
  const { data: client, isPending, error } = useClient(clientId);

  if (isPending) {
    return <Loader size="sm" />;
  }
  if (error) {
    return <Alert color="red">{error.message}</Alert>;
  }

  const notes = [
    { label: 'Причина обращения', value: client.reason_for_visit },
    { label: 'Здоровье, жалобы', value: client.health_notes },
    { label: 'Служебные пометки', value: client.internal_notes },
  ].filter((note) => note.value);

  return (
    <Stack gap="xs">
      <div>
        <Text fw={600}>{client.full_name}</Text>
        <Group gap="md">
          <Anchor href={`tel:${client.phone}`} size="sm">
            {client.phone}
          </Anchor>
          {client.email && (
            <Anchor href={`mailto:${client.email}`} size="sm">
              {client.email}
            </Anchor>
          )}
        </Group>
        {Object.entries(client.socials).map(([network, handle]) => (
          <Text key={network} size="sm" c="dimmed">
            {network}: {handle}
          </Text>
        ))}
      </div>
      {client.anonymized_at && (
        // Обезличенного не записывают (ADR-0034).
        <Alert color="gray">Клиент обезличен — записать можно только другого клиента.</Alert>
      )}
      {notes.map((note) => (
        <div key={note.label}>
          <Text size="sm" c="dimmed">
            {note.label}
          </Text>
          <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>
            {note.value}
          </Text>
        </div>
      ))}
    </Stack>
  );
}

interface BookInquiryModalProps {
  inquiry: Inquiry;
  slot: Slot;
  onBack: () => void;
  onBooked: () => void;
}

/** Запись по заявке: клиент заявки подставлен, его можно заменить (ADR-0035). */
function BookInquiryModal({ inquiry, slot, onBack, onBooked }: BookInquiryModalProps) {
  const { data: catalog } = useCatalog();
  const labels = useSlotLabels()(slot);
  const now = useNow();
  const client = inquiry.client;
  const servicePrice =
    catalog?.services.find((service) => service.id === slot.service_id)?.price_amount ?? 0;

  return (
    <BookSlotModal
      slotId={slot.id}
      servicePrice={servicePrice}
      started={Date.parse(slot.starts_at) <= now}
      inquiryId={inquiry.id}
      initialClient={client && !client.anonymized_at ? client : null}
      summary={
        <Paper withBorder p="sm">
          <Group justify="space-between" wrap="nowrap" align="flex-start">
            <div>
              <Text fw={500}>
                {dayjs(slot.starts_at).format('dd, D MMMM')} ·{' '}
                {formatTimeRange(slot.starts_at, slot.ends_at)}
              </Text>
              <Text size="sm" c="dimmed">
                {labels.service} · {labels.specialist} · {labels.room}
              </Text>
            </div>
            <Button variant="subtle" size="xs" onClick={onBack}>
              Другое занятие
            </Button>
          </Group>
        </Paper>
      }
      onClose={onBack}
      onBooked={onBooked}
    />
  );
}

interface RejectInquiryModalProps {
  inquiry: Inquiry;
  onClose: () => void;
  onRejected: () => void;
}

// Причина отказа обязательна (ADR-0005); отказ необратим — окно служит и подтверждением.
function RejectInquiryModal({ inquiry, onClose, onRejected }: RejectInquiryModalProps) {
  const reject = useRejectInquiry();
  const [reason, setReason] = useState('');

  function submit() {
    reject.mutate(
      { inquiryId: inquiry.id, reason: reason.trim() },
      {
        onSuccess: () => {
          notifications.show({ color: 'gray', message: 'Отказ по заявке сохранён' });
          onRejected();
        },
      },
    );
  }

  return (
    <Modal opened onClose={onClose} title="Отказ по заявке">
      <Stack>
        <Text size="sm">{inquiry.client?.full_name ?? 'Клиент удалён'}</Text>
        <Textarea
          label="Причина"
          placeholder="Например: не дозвонились, услуга не подходит"
          value={reason}
          onChange={(event) => setReason(event.currentTarget.value)}
          maxLength={4000}
          autosize
          minRows={2}
          data-autofocus
        />
        <Text size="xs" c="dimmed">
          Отказ не отменить: заявка уйдёт из списка.
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>
            Отмена
          </Button>
          <Button
            color="red"
            onClick={submit}
            disabled={reason.trim() === ''}
            loading={reject.isPending}
          >
            Отказать
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
