import { NumberInput, TextInput, Textarea } from '@mantine/core';
import { useForm } from '@mantine/form';
import { notifications } from '@mantine/notifications';

import type { Schemas } from '../api/client';
import { useDeleteService, useSaveService } from '../api/queries';
import { toKopecks } from '../format';
import { EntityModal } from './EntityModal';

interface ServiceModalProps {
  /** `null` — новая услуга. */
  service: Schemas['ServiceOut'] | null;
  onClose: () => void;
}

export function ServiceModal({ service, onClose }: ServiceModalProps) {
  const save = useSaveService();
  const remove = useDeleteService();
  const form = useForm<{ name: string; price: number | string; description: string }>({
    initialValues: {
      name: service?.name ?? '',
      price: service ? service.price_amount / 100 : '',
      description: service?.description ?? '',
    },
    validate: {
      name: (value) => (value.trim() ? null : 'Укажите название'),
      price: (value) => (typeof value === 'number' && value >= 0 ? null : 'Укажите цену'),
    },
  });

  function submit() {
    if (form.validate().hasErrors) {
      return;
    }
    const values = form.getValues();
    save.mutate(
      {
        id: service?.id ?? null,
        body: {
          name: values.name.trim(),
          price_amount: toKopecks(Number(values.price)),
          description: values.description.trim() || null,
        },
      },
      {
        onSuccess: (saved) => {
          notifications.show({ color: 'green', message: `Услуга «${saved.name}» сохранена` });
          onClose();
        },
      },
    );
  }

  return (
    <EntityModal
      title={service ? 'Услуга' : 'Новая услуга'}
      deleteName={service?.name ?? null}
      deleteNote="Связи услуги со специалистами снимутся."
      saving={save.isPending}
      deleting={remove.isPending}
      onSave={submit}
      onDelete={() =>
        service && remove.mutate({ id: service.id, name: service.name }, { onSuccess: onClose })
      }
      onClose={onClose}
    >
      <TextInput
        label="Название"
        withAsterisk
        maxLength={200}
        data-autofocus
        key={form.key('name')}
        {...form.getInputProps('name')}
      />
      <NumberInput
        label="Цена, ₽"
        description={service ? 'Новая цена — для новых записей, у записанных сумма не меняется' : undefined}
        withAsterisk
        min={0}
        decimalScale={2}
        thousandSeparator=" "
        key={form.key('price')}
        {...form.getInputProps('price')}
      />
      <Textarea
        label="Описание"
        maxLength={4000}
        autosize
        minRows={2}
        key={form.key('description')}
        {...form.getInputProps('description')}
      />
    </EntityModal>
  );
}
