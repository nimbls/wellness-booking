import { Alert, Button, Group, Modal, Stack, Text } from '@mantine/core';
import { type ReactNode, useState } from 'react';

interface EntityModalProps {
  title: string;
  /** Название записи для подтверждения удаления; `null` — новая запись, удалять нечего. */
  deleteName: string | null;
  /** Что ещё произойдёт при удалении, кроме самого удаления. */
  deleteNote: string;
  saving: boolean;
  deleting: boolean;
  onSave: () => void;
  onDelete: () => void;
  onClose: () => void;
  children: ReactNode;
}

/** Форма записи справочника. Удаление — необратимое действие, только после
 * подтверждения (`docs/status.md`). */
export function EntityModal({
  title,
  deleteName,
  deleteNote,
  saving,
  deleting,
  onSave,
  onDelete,
  onClose,
  children,
}: EntityModalProps) {
  const [confirming, setConfirming] = useState(false);
  const busy = saving || deleting;

  return (
    <Modal opened onClose={onClose} title={title} size="lg">
      {confirming && deleteName !== null ? (
        <Stack>
          <Text>Удалить «{deleteName}»?</Text>
          <Alert color="yellow">
            {deleteNote} Прошлые занятия сохранятся. Вернуть запись из интерфейса нельзя.
          </Alert>
          <Group justify="flex-end">
            <Button variant="default" onClick={() => setConfirming(false)} disabled={deleting}>
              Не удалять
            </Button>
            <Button color="red" onClick={onDelete} loading={deleting}>
              Удалить
            </Button>
          </Group>
        </Stack>
      ) : (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            onSave();
          }}
        >
          <Stack>
            {children}
            <Group justify="space-between">
              {deleteName !== null ? (
                <Button
                  variant="subtle"
                  color="red"
                  onClick={() => setConfirming(true)}
                  disabled={busy}
                >
                  Удалить
                </Button>
              ) : (
                <span />
              )}
              <Group>
                <Button variant="default" onClick={onClose} disabled={busy}>
                  Отмена
                </Button>
                <Button type="submit" loading={saving}>
                  Сохранить
                </Button>
              </Group>
            </Group>
          </Stack>
        </form>
      )}
    </Modal>
  );
}
