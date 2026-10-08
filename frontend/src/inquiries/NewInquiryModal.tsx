import { Alert, Button, Group, Loader, Modal, Stack, Text, TextInput, Textarea } from '@mantine/core';
import { useForm } from '@mantine/form';
import { useDebouncedValue, useMediaQuery } from '@mantine/hooks';
import { notifications } from '@mantine/notifications';
import { useState } from 'react';

import { type SlotFilters, useClientSearch, useCreateInquiry } from '../api/queries';
import { SlotFiltersBar } from '../calendar/SlotFiltersBar';
import { MOBILE_QUERY } from '../layout/AppLayout';

interface NewInquiryValues {
  phone: string;
  full_name: string;
  email: string;
  reason_for_visit: string;
  health_notes: string;
  comment: string;
}

const MIN_PHONE_DIGITS = 11;

/** Цифры телефона, номер с 8 — с кодом 7, как `phone_digits` модуля. */
function phoneDigits(raw: string): string {
  const digits = raw.replace(/\D/g, '');
  return digits.length === MIN_PHONE_DIGITS && digits.startsWith('8')
    ? `7${digits.slice(1)}`
    : digits;
}

interface NewInquiryModalProps {
  onClose: () => void;
  onCreated: (inquiryId: string) => void;
}

/** Заявка, принятая по телефону; автор — оператор (ADR-0058, ADR-0060). Клиент с тем же
 * телефоном уже есть — заявка привяжется к нему, его данные не изменятся (ADR-0036):
 * поля клиента прячутся, новое пишется в комментарий. */
export function NewInquiryModal({ onClose, onCreated }: NewInquiryModalProps) {
  const isMobile = useMediaQuery(MOBILE_QUERY) ?? false;
  const createInquiry = useCreateInquiry();
  const [filters, setFilters] = useState<SlotFilters>({ roomId: null, specialistId: null });
  const [serviceId, setServiceId] = useState<string | null>(null);
  const form = useForm<NewInquiryValues>({
    initialValues: {
      phone: '',
      full_name: '',
      email: '',
      reason_for_visit: '',
      health_notes: '',
      comment: '',
    },
    validate: {
      phone: (value) =>
        phoneDigits(value).length >= MIN_PHONE_DIGITS ? null : 'Телефон с кодом страны',
    },
  });

  // Клиент ищется по полному номеру: поиск по части телефона (ADR-0055) и точное
  // совпадение среди найденных. Обезличенные не находятся — заявка заведёт нового.
  const digits = phoneDigits(form.values.phone);
  const [debounced] = useDebouncedValue(digits.length >= MIN_PHONE_DIGITS ? digits : '', 300);
  const { data: found, isFetching } = useClientSearch(debounced);
  const existing =
    debounced === digits ? (found?.find((client) => client.phone === `+${digits}`) ?? null) : null;

  function submit() {
    const values = form.getValues();
    // ФИО нужно только новому клиенту: найденного заявка не меняет.
    const nameMissing = existing === null && !values.full_name.trim();
    if (form.validate().hasErrors || nameMissing) {
      if (nameMissing) {
        form.setFieldError('full_name', 'Укажите ФИО');
      }
      return;
    }
    const clientField = (value: string) => (existing ? null : value.trim() || null);
    createInquiry.mutate(
      {
        phone: values.phone,
        full_name: existing ? existing.full_name : values.full_name.trim(),
        email: clientField(values.email),
        reason_for_visit: clientField(values.reason_for_visit),
        health_notes: clientField(values.health_notes),
        service_id: serviceId,
        room_id: filters.roomId,
        specialist_id: filters.specialistId,
        comment: values.comment.trim() || null,
      },
      {
        onSuccess: (inquiry) => {
          notifications.show({ color: 'green', message: 'Заявка создана' });
          onCreated(inquiry.id);
        },
      },
    );
  }

  return (
    <Modal opened onClose={onClose} title="Новая заявка" size="lg" fullScreen={isMobile}>
      <Stack>
        <TextInput
          label="Телефон"
          withAsterisk
          type="tel"
          placeholder="+7 900 000-00-00"
          maxLength={32}
          rightSection={isFetching ? <Loader size="xs" /> : null}
          autoFocus
          {...form.getInputProps('phone')}
        />
        {existing ? (
          <Alert color="blue" title={existing.full_name}>
            Клиент уже есть: заявка привяжется к нему, его данные не изменятся. Новое о клиенте
            запишите в комментарий.
          </Alert>
        ) : (
          <>
            <TextInput label="ФИО" withAsterisk maxLength={200} {...form.getInputProps('full_name')} />
            <TextInput label="Эл. почта" type="email" maxLength={254} {...form.getInputProps('email')} />
            <Textarea
              label="Причина обращения"
              autosize
              maxLength={4000}
              {...form.getInputProps('reason_for_visit')}
            />
            <Textarea
              label="Состояние здоровья, жалобы"
              autosize
              maxLength={4000}
              {...form.getInputProps('health_notes')}
            />
          </>
        )}
        <Stack gap={4}>
          <Text fw={500} size="sm">
            Пожелания
          </Text>
          <SlotFiltersBar
            filters={filters}
            onChange={setFilters}
            serviceId={serviceId}
            onServiceChange={setServiceId}
          />
        </Stack>
        <Textarea
          label="Комментарий"
          autosize
          minRows={2}
          maxLength={4000}
          {...form.getInputProps('comment')}
        />
        {createInquiry.error && <Alert color="red">{createInquiry.error.message}</Alert>}
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose} disabled={createInquiry.isPending}>
            Отмена
          </Button>
          <Button onClick={submit} loading={createInquiry.isPending}>
            Создать
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
