import { Stack, TextInput, Textarea } from '@mantine/core';
import { useForm, type UseFormReturnType } from '@mantine/form';

import type { Schemas } from '../api/client';

export interface NewClientValues {
  full_name: string;
  phone: string;
  email: string;
  reason_for_visit: string;
  health_notes: string;
  internal_notes: string;
}

export type NewClientForm = UseFormReturnType<NewClientValues>;

/** Форма клиента без заявки: обязательны ФИО и телефон (ADR-0055). */
export function useNewClientForm(initial: Partial<NewClientValues> = {}): NewClientForm {
  return useForm<NewClientValues>({
    initialValues: {
      full_name: '',
      phone: '',
      email: '',
      reason_for_visit: '',
      health_notes: '',
      internal_notes: '',
      ...initial,
    },
    validate: {
      full_name: (value) => (value.trim() ? null : 'Укажите ФИО'),
      phone: (value) => (value.replace(/\D/g, '').length >= 11 ? null : 'Телефон с кодом страны'),
    },
  });
}

/** Набранное в поиске — в форму: цифры — в телефон, остальное — в ФИО. */
export function valuesFromSearch(query: string): Partial<NewClientValues> {
  const typed = query.trim();
  return /\d/.test(typed) ? { phone: typed } : { full_name: typed };
}

export function toClientIn(values: NewClientValues): Schemas['ClientIn'] {
  return {
    full_name: values.full_name.trim(),
    phone: values.phone,
    email: values.email.trim() || null,
    reason_for_visit: values.reason_for_visit.trim() || null,
    health_notes: values.health_notes.trim() || null,
    internal_notes: values.internal_notes.trim() || null,
  };
}

export function NewClientFields({ form }: { form: NewClientForm }) {
  return (
    <Stack gap="xs">
      <TextInput label="ФИО" withAsterisk maxLength={200} {...form.getInputProps('full_name')} />
      <TextInput
        label="Телефон"
        withAsterisk
        type="tel"
        placeholder="+7 900 000-00-00"
        maxLength={32}
        {...form.getInputProps('phone')}
      />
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
      <Textarea
        label="Служебные пометки"
        description="Клиенту не показываются"
        autosize
        maxLength={4000}
        {...form.getInputProps('internal_notes')}
      />
    </Stack>
  );
}
