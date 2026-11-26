import {
  Alert,
  Badge,
  Button,
  Code,
  CopyButton,
  Group,
  Loader,
  Modal,
  Paper,
  SegmentedControl,
  Stack,
  Text,
  Title,
} from '@mantine/core';
import { IconCopy, IconLink, IconShare, IconVideo } from '@tabler/icons-react';
import dayjs from 'dayjs';
import { useState } from 'react';

import type { Schemas } from '../api/client';
import { useCalls, useCreateCall, useEndCall, useMe } from '../api/queries';
import '../calendar/dates';

type CallLink = Schemas['CallLinkOut'];
type CallStatus = CallLink['status'];
type CallKind = CallLink['kind'];

const KINDS: { value: CallKind; label: string }[] = [
  { value: 'individual', label: 'Индивидуальный' },
  { value: 'group', label: 'Групповой' },
];

const STATUS: Record<CallStatus, { label: string; color: string }> = {
  waiting: { label: 'Ждёт тренера', color: 'blue' },
  started: { label: 'Идёт', color: 'green' },
  ended: { label: 'Завершён', color: 'gray' },
  expired: { label: 'Истекла', color: 'gray' },
};

/** Адрес страницы звонка: код клиента или вход тренера по id ссылки (ADR-0065). */
export function clientCallUrl(code: string): string {
  return `${window.location.origin}/app/call.html#${code}`;
}

function openAsTrainer(callId: string) {
  window.open(`/app/call.html#trainer=${callId}`, '_blank', 'noopener');
}

function formatTime(value: string): string {
  return dayjs(value).format('D MMMM, HH:mm');
}

/** Видеозвонки с клиентами: ссылка, вход, завершение. Только владелец (ADR-0064, ADR-0065).
 * Групповой звонок — одна ссылка на всех, клиенты видят только тренера (ADR-0067). */
export function CallsPage() {
  const { data: me } = useMe();
  const { data: calls, isPending } = useCalls();
  const createCall = useCreateCall();
  const [kind, setKind] = useState<CallKind>('individual');
  const [created, setCreated] = useState<Schemas['CallLinkCreatedOut'] | null>(null);
  const [ending, setEnding] = useState<CallLink | null>(null);

  if (me && me.role !== 'owner') {
    return <Alert color="gray">Раздел доступен только владельцу.</Alert>;
  }

  return (
    <Stack maw={720}>
      <Group justify="space-between">
        <Title order={3}>Звонки</Title>
        <Group gap="xs">
          <SegmentedControl
            data={KINDS}
            value={kind}
            onChange={(value) => setKind(value as CallKind)}
          />
          <Button
            leftSection={<IconLink size={18} />}
            loading={createCall.isPending}
            onClick={() => createCall.mutate(kind, { onSuccess: setCreated })}
          >
            Новая ссылка
          </Button>
        </Group>
      </Group>
      <Text size="sm" c="dimmed">
        Ссылку отправьте клиенту по SMS или в мессенджере. Клиент откроет её в браузере
        телефона или компьютера, без регистрации. Групповой звонок — одна ссылка на всех:
        клиенты вводят имя, видят и слышат только вас, вы видите и слышите всех.
      </Text>

      {isPending && <Loader />}
      {calls?.length === 0 && <Text c="dimmed">Ссылок пока нет.</Text>}
      {calls?.map((call) => (
        <CallRow key={call.id} call={call} onEnd={() => setEnding(call)} />
      ))}

      <CreatedModal created={created} onClose={() => setCreated(null)} />
      <EndModal call={ending} onClose={() => setEnding(null)} />
    </Stack>
  );
}

function isActive(call: CallLink): boolean {
  return call.status === 'waiting' || call.status === 'started';
}

function CallRow({ call, onEnd }: { call: CallLink; onEnd: () => void }) {
  const status = STATUS[call.status];
  return (
    <Paper withBorder p="sm">
      <Group justify="space-between" wrap="wrap" gap="xs">
        <Stack gap={2}>
          <Group gap="xs">
            <Text fw={500}>Ссылка от {formatTime(call.created_at)}</Text>
            <Badge color={status.color} variant="light">
              {status.label}
            </Badge>
            {call.kind === 'group' && (
              <Badge color="violet" variant="light">
                Групповой
              </Badge>
            )}
          </Group>
          <Text size="sm" c="dimmed">
            {isActive(call)
              ? `Действует до ${formatTime(call.ends_at)}`
              : call.ended_at
                ? `Завершён ${formatTime(call.ended_at)}`
                : `Истекла ${formatTime(call.expires_at)}`}
          </Text>
        </Stack>
        {isActive(call) && (
          <Group gap="xs">
            <Button
              size="xs"
              leftSection={<IconVideo size={16} />}
              onClick={() => openAsTrainer(call.id)}
            >
              Войти
            </Button>
            <Button size="xs" variant="light" color="red" onClick={onEnd}>
              Завершить
            </Button>
          </Group>
        )}
      </Group>
    </Paper>
  );
}

function CreatedModal({
  created,
  onClose,
}: {
  created: Schemas['CallLinkCreatedOut'] | null;
  onClose: () => void;
}) {
  const url = created ? clientCallUrl(created.code) : '';
  const canShare = typeof navigator.share === 'function';

  function share() {
    navigator
      .share({ title: 'Видеозвонок', text: 'Ссылка на видеозвонок с тренером', url })
      .catch(() => {
        // отменено пользователем
      });
  }

  return (
    <Modal
      opened={created !== null}
      onClose={onClose}
      title={created?.link.kind === 'group' ? 'Ссылка для группы' : 'Ссылка для клиента'}
    >
      {created && (
        <Stack>
          <Code block style={{ wordBreak: 'break-all', whiteSpace: 'pre-wrap' }}>
            {url}
          </Code>
          <Group grow>
            <CopyButton value={url}>
              {({ copied, copy }) => (
                <Button
                  variant="light"
                  leftSection={<IconCopy size={18} />}
                  color={copied ? 'green' : undefined}
                  onClick={copy}
                >
                  {copied ? 'Скопировано' : 'Копировать'}
                </Button>
              )}
            </CopyButton>
            {canShare && (
              <Button variant="light" leftSection={<IconShare size={18} />} onClick={share}>
                Отправить
              </Button>
            )}
          </Group>
          <Text size="sm" c="dimmed">
            Ссылка показывается один раз: сохраните или отправьте её сейчас. Действует до{' '}
            {formatTime(created.link.expires_at)}; после вашего входа — до конца звонка.
          </Text>
          <Button
            leftSection={<IconVideo size={18} />}
            onClick={() => {
              openAsTrainer(created.link.id);
              onClose();
            }}
          >
            Войти в звонок
          </Button>
        </Stack>
      )}
    </Modal>
  );
}

function EndModal({ call, onClose }: { call: CallLink | null; onClose: () => void }) {
  const endCall = useEndCall();
  return (
    <Modal opened={call !== null} onClose={onClose} title="Завершить звонок?">
      <Stack>
        <Text size="sm">
          {call?.kind === 'group' ? 'Клиенты будут отключены' : 'Клиент будет отключён'},
          ссылка перестанет работать. Отменить это нельзя — для
          нового звонка понадобится новая ссылка.
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>
            Отмена
          </Button>
          <Button
            color="red"
            loading={endCall.isPending}
            onClick={() => call && endCall.mutate(call.id, { onSuccess: onClose })}
          >
            Завершить
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
