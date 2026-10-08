import { Checkbox, Group, Stack, Text, TextInput, Textarea } from '@mantine/core';
import { useForm } from '@mantine/form';
import { notifications } from '@mantine/notifications';
import { useState } from 'react';

import type { Schemas } from '../api/client';
import { useDeleteSpecialist, useSaveSpecialist, useSetSpecialistLinks } from '../api/queries';
import { formatAmount } from '../format';
import { EntityModal } from './EntityModal';
import { byName } from './sort';

interface SpecialistModalProps {
  /** `null` — новый специалист. */
  specialist: Schemas['SpecialistOut'] | null;
  catalog: Schemas['CatalogOut'];
  onClose: () => void;
}

/** Специалист с его услугами и залами: слот и правило расписания можно завести, только если
 * специалист оказывает услугу и работает в зале (ADR-0031). */
export function SpecialistModal({ specialist, catalog, onClose }: SpecialistModalProps) {
  // Специалист уже создан, а связи не сохранились: повтор не заведёт его второй раз.
  const [savedId, setSavedId] = useState<string | null>(specialist?.id ?? null);
  const save = useSaveSpecialist();
  const setLinks = useSetSpecialistLinks();
  const remove = useDeleteSpecialist();

  const linkedServices = catalog.specialist_services
    .filter((link) => link.specialist_id === savedId)
    .map((link) => link.service_id);
  const linkedRooms = catalog.room_specialists
    .filter((link) => link.specialist_id === savedId)
    .map((link) => link.room_id);

  const form = useForm({
    initialValues: {
      full_name: specialist?.full_name ?? '',
      phone: specialist?.phone ?? '',
      public_bio: specialist?.public_bio ?? '',
      services: linkedServices,
      rooms: linkedRooms,
    },
    validate: {
      full_name: (value) => (value.trim() ? null : 'Укажите ФИО'),
      phone: (value) => (value.replace(/\D/g, '').length >= 11 ? null : 'Телефон с кодом страны'),
    },
  });

  async function submit() {
    if (form.validate().hasErrors) {
      return;
    }
    const values = form.getValues();
    let saved: Schemas['SpecialistOut'];
    try {
      saved = await save.mutateAsync({
        id: savedId,
        body: {
          full_name: values.full_name.trim(),
          phone: values.phone,
          public_bio: values.public_bio.trim() || null,
        },
      });
    } catch {
      return;
    }
    setSavedId(saved.id);
    try {
      await setLinks.mutateAsync({
        specialistId: saved.id,
        addServices: values.services.filter((id) => !linkedServices.includes(id)),
        removeServices: linkedServices.filter((id) => !values.services.includes(id)),
        addRooms: values.rooms.filter((id) => !linkedRooms.includes(id)),
        removeRooms: linkedRooms.filter((id) => !values.rooms.includes(id)),
      });
    } catch {
      return;
    }
    notifications.show({ color: 'green', message: `${saved.full_name}: сохранено` });
    onClose();
  }

  return (
    <EntityModal
      title={specialist ? 'Специалист' : 'Новый специалист'}
      deleteName={specialist?.full_name ?? null}
      deleteNote="Связи специалиста с услугами и залами снимутся."
      saving={save.isPending || setLinks.isPending}
      deleting={remove.isPending}
      onSave={() => void submit()}
      onDelete={() =>
        specialist &&
        remove.mutate({ id: specialist.id, name: specialist.full_name }, { onSuccess: onClose })
      }
      onClose={onClose}
    >
      <TextInput
        label="ФИО"
        withAsterisk
        maxLength={200}
        data-autofocus
        key={form.key('full_name')}
        {...form.getInputProps('full_name')}
      />
      <TextInput
        label="Телефон"
        withAsterisk
        type="tel"
        placeholder="+7 900 000-00-00"
        maxLength={32}
        key={form.key('phone')}
        {...form.getInputProps('phone')}
      />
      <Textarea
        label="О специалисте"
        description="Публичное описание"
        maxLength={4000}
        autosize
        minRows={2}
        key={form.key('public_bio')}
        {...form.getInputProps('public_bio')}
      />
      <LinkGroup
        label="Оказывает услуги"
        empty="Услуг пока нет"
        items={[...catalog.services].sort(byName((s) => s.name)).map((service) => ({
          id: service.id,
          label: service.name,
          note: formatAmount(service.price_amount),
        }))}
        inputProps={{ key: form.key('services'), ...form.getInputProps('services') }}
      />
      <LinkGroup
        label="Работает в залах"
        empty="Залов пока нет"
        items={[...catalog.rooms].sort(byName((r) => r.name)).map((room) => ({
          id: room.id,
          label: room.name,
        }))}
        inputProps={{ key: form.key('rooms'), ...form.getInputProps('rooms') }}
      />
      {savedId !== null && (
        <Text size="xs" c="dimmed">
          Снятая связь не меняет уже созданные занятия.
        </Text>
      )}
    </EntityModal>
  );
}

interface LinkGroupProps {
  label: string;
  empty: string;
  items: { id: string; label: string; note?: string }[];
  inputProps: Record<string, unknown>;
}

function LinkGroup({ label, empty, items, inputProps }: LinkGroupProps) {
  return (
    <Checkbox.Group label={label} {...inputProps}>
      {items.length === 0 ? (
        <Text size="sm" c="dimmed" mt="xs">
          {empty}
        </Text>
      ) : (
        <Stack gap="xs" mt="xs">
          {items.map((item) => (
            <Checkbox
              key={item.id}
              value={item.id}
              label={
                <Group gap="xs">
                  <span>{item.label}</span>
                  {item.note && (
                    <Text span size="sm" c="dimmed">
                      {item.note}
                    </Text>
                  )}
                </Group>
              }
            />
          ))}
        </Stack>
      )}
    </Checkbox.Group>
  );
}
