import { TextInput, Textarea } from '@mantine/core';
import { useForm } from '@mantine/form';
import { notifications } from '@mantine/notifications';

import type { Schemas } from '../api/client';
import { useDeleteRoom, useSaveRoom } from '../api/queries';
import { EntityModal } from './EntityModal';

interface RoomModalProps {
  /** `null` — новый зал. */
  room: Schemas['RoomOut'] | null;
  onClose: () => void;
}

export function RoomModal({ room, onClose }: RoomModalProps) {
  const save = useSaveRoom();
  const remove = useDeleteRoom();
  const form = useForm({
    initialValues: { name: room?.name ?? '', description: room?.description ?? '' },
    validate: { name: (value) => (value.trim() ? null : 'Укажите название') },
  });

  function submit() {
    if (form.validate().hasErrors) {
      return;
    }
    const values = form.getValues();
    save.mutate(
      {
        id: room?.id ?? null,
        body: { name: values.name.trim(), description: values.description.trim() || null },
      },
      {
        onSuccess: (saved) => {
          notifications.show({ color: 'green', message: `Зал «${saved.name}» сохранён` });
          onClose();
        },
      },
    );
  }

  return (
    <EntityModal
      title={room ? 'Зал' : 'Новый зал'}
      deleteName={room?.name ?? null}
      deleteNote="Связи зала со специалистами снимутся."
      saving={save.isPending}
      deleting={remove.isPending}
      onSave={submit}
      onDelete={() => room && remove.mutate({ id: room.id, name: room.name }, { onSuccess: onClose })}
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
