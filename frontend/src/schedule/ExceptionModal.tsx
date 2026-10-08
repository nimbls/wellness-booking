import { Alert, Button, Group, Modal, Select, Stack, Text, Textarea } from '@mantine/core';
import { DatePickerInput, type DatesRangeValue } from '@mantine/dates';
import { useForm } from '@mantine/form';
import { notifications } from '@mantine/notifications';
import { useState } from 'react';

import type { Schemas } from '../api/client';
import { useCreateScheduleException, useDeleteScheduleException } from '../api/queries';
import { byName } from '../catalog/sort';
import { formatPeriod } from './labels';
import type { Review } from './ReviewPanel';
import type { RuleLabels } from './RuleModal';

interface ExceptionModalProps {
  /** `null` — новое исключение. */
  exception: Schemas['ScheduleExceptionOut'] | null;
  catalog: Schemas['CatalogOut'];
  labels: RuleLabels;
  /** `review` — будущие слоты в периоде нового исключения: отменяет их оператор. */
  onDone: (review: Review | null) => void;
  onClose: () => void;
}

/** Отпуск, болезнь, разовая отмена по специалисту и/или залу. Исключение не меняет уже
 * созданные слоты (ADR-0030, ADR-0053). */
export function ExceptionModal({ exception, catalog, labels, onDone, onClose }: ExceptionModalProps) {
  return (
    <Modal opened onClose={onClose} title={exception ? 'Исключение' : 'Новое исключение'} size="lg">
      {exception ? (
        <ExceptionView exception={exception} labels={labels} onDone={onDone} onClose={onClose} />
      ) : (
        <NewException catalog={catalog} onDone={onDone} onCancel={onClose} />
      )}
    </Modal>
  );
}

function ExceptionView({
  exception,
  labels,
  onDone,
  onClose,
}: {
  exception: Schemas['ScheduleExceptionOut'];
  labels: RuleLabels;
  onDone: (review: Review | null) => void;
  onClose: () => void;
}) {
  const remove = useDeleteScheduleException();
  const [confirming, setConfirming] = useState(false);

  function submit() {
    remove.mutate(exception.id, {
      onSuccess: () => {
        notifications.show({ color: 'gray', message: 'Исключение удалено' });
        onDone(null);
      },
    });
  }

  return (
    <Stack>
      <div>
        <Text fw={600}>{formatPeriod(exception.date_from, exception.date_to)}</Text>
        <Text size="sm">{exceptionSubject(exception, labels)}</Text>
        {exception.reason && (
          <Text size="sm" c="dimmed">
            {exception.reason}
          </Text>
        )}
      </div>
      {confirming ? (
        <>
          <Alert color="yellow">
            Слоты на эти даты создаст следующая ночная генерация, если их ещё нет. Отменённые
            слоты не вернутся.
          </Alert>
          <Group justify="flex-end">
            <Button variant="default" onClick={() => setConfirming(false)} disabled={remove.isPending}>
              Не удалять
            </Button>
            <Button color="red" onClick={submit} loading={remove.isPending}>
              Удалить
            </Button>
          </Group>
        </>
      ) : (
        <Group justify="space-between">
          <Button variant="subtle" color="red" onClick={() => setConfirming(true)}>
            Удалить
          </Button>
          <Button variant="default" onClick={onClose}>
            Закрыть
          </Button>
        </Group>
      )}
    </Stack>
  );
}

interface ExceptionValues {
  specialist_id: string | null;
  room_id: string | null;
  period: DatesRangeValue<string>;
  reason: string;
}

function NewException({
  catalog,
  onDone,
  onCancel,
}: {
  catalog: Schemas['CatalogOut'];
  onDone: (review: Review | null) => void;
  onCancel: () => void;
}) {
  const create = useCreateScheduleException();
  const form = useForm<ExceptionValues>({
    initialValues: { specialist_id: null, room_id: null, period: [null, null], reason: '' },
    validate: {
      // Нужен хотя бы один из специалиста и зала (`entities.md`).
      specialist_id: (value, values) =>
        value || values.room_id ? null : 'Выберите специалиста или зал',
      period: ([from, to]) => (from && to ? null : 'Укажите период'),
    },
  });
  const specialists = [...catalog.specialists]
    .sort(byName((s) => s.full_name))
    .map((s) => ({ value: s.id, label: s.full_name }));
  const rooms = [...catalog.rooms]
    .sort(byName((r) => r.name))
    .map((r) => ({ value: r.id, label: r.name }));

  function submit() {
    if (form.validate().hasErrors) {
      return;
    }
    const values = form.getValues();
    const [from, to] = values.period;
    if (!from || !to) {
      return;
    }
    create.mutate(
      {
        specialist_id: values.specialist_id,
        room_id: values.room_id,
        date_from: from,
        date_to: to,
        reason: values.reason.trim() || null,
      },
      {
        onSuccess: ({ affected_slots }) => {
          notifications.show({ color: 'green', message: 'Исключение добавлено' });
          onDone(
            affected_slots.length === 0
              ? null
              : {
                  title: 'Слоты в периоде исключения не отменены',
                  note:
                    'Исключение не трогает уже созданные слоты. Откройте те, что не состоятся, отмените их и предупредите записанных клиентов.',
                  slots: affected_slots,
                },
          );
        },
      },
    );
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <Stack>
        <Group grow align="flex-start">
          <Select
            label="Специалист"
            placeholder="Любой"
            searchable
            clearable
            data={specialists}
            data-autofocus
            key={form.key('specialist_id')}
            {...form.getInputProps('specialist_id')}
          />
          <Select
            label="Зал"
            placeholder="Любой"
            clearable
            data={rooms}
            key={form.key('room_id')}
            {...form.getInputProps('room_id')}
          />
        </Group>
        <Text size="xs" c="dimmed">
          Специалист — не принимает ни в одном зале; зал — закрыт для всех. Оба — не
          создаются слоты и специалиста, и зала.
        </Text>
        <DatePickerInput
          type="range"
          label="Период"
          withAsterisk
          valueFormat="D MMMM YYYY"
          allowSingleDateInRange
          key={form.key('period')}
          {...form.getInputProps('period')}
        />
        <Textarea
          label="Причина"
          placeholder="Отпуск, болезнь, ремонт"
          maxLength={4000}
          autosize
          minRows={2}
          key={form.key('reason')}
          {...form.getInputProps('reason')}
        />
        <Group justify="flex-end">
          <Button variant="default" onClick={onCancel} disabled={create.isPending}>
            Отмена
          </Button>
          <Button type="submit" loading={create.isPending}>
            Добавить
          </Button>
        </Group>
      </Stack>
    </form>
  );
}

export function exceptionSubject(
  exception: Schemas['ScheduleExceptionOut'],
  labels: RuleLabels,
): string {
  return [
    exception.specialist_id && labels.specialist(exception.specialist_id),
    exception.room_id && labels.room(exception.room_id),
  ]
    .filter(Boolean)
    .join(' · ');
}
