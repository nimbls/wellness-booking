import {
  Alert,
  Badge,
  Button,
  Group,
  Loader,
  Paper,
  Stack,
  Switch,
  Tabs,
  Text,
  Title,
  UnstyledButton,
} from '@mantine/core';
import { useMediaQuery } from '@mantine/hooks';
import { IconPlus } from '@tabler/icons-react';
import dayjs from 'dayjs';
import { useMemo, useState } from 'react';

import type { Schemas } from '../api/client';
import {
  type SlotFilters,
  useCatalog,
  useCatalogWithDeleted,
  useScheduleExceptions,
  useScheduleRules,
} from '../api/queries';
import { dayKey } from '../calendar/dates';
import { SlotDrawer } from '../calendar/SlotDrawer';
import { SlotFiltersBar } from '../calendar/SlotFiltersBar';
import { useNow } from '../calendar/useNow';
import { MOBILE_QUERY } from '../layout/AppLayout';
import { ExceptionModal, exceptionSubject } from './ExceptionModal';
import { formatPeriod, formatTime, ruleState, WEEKDAY_TITLES } from './labels';
import { type Review, ReviewPanel } from './ReviewPanel';
import { type RuleLabels, RuleModal } from './RuleModal';

type Tab = 'rules' | 'exceptions';

/** Открытая форма: `item === null` — новая запись. */
type Editing =
  | { tab: 'rules'; item: Schemas['ScheduleRuleOut'] | null }
  | { tab: 'exceptions'; item: Schemas['ScheduleExceptionOut'] | null };

/** Правила расписания по дням недели и исключения (ADR-0002, ADR-0053). Слоты, которые
 * изменение оставило с записями, показываются здесь же и открываются в панели слота. */
export function SchedulePage() {
  const isMobile = useMediaQuery(MOBILE_QUERY) ?? false;
  const now = useNow();
  const today = dayKey(dayjs(now));
  const { data: catalog } = useCatalog();
  const { data: catalogWithDeleted } = useCatalogWithDeleted();
  const rules = useScheduleRules();
  const exceptions = useScheduleExceptions();
  const [tab, setTab] = useState<Tab>('rules');
  const [filters, setFilters] = useState<SlotFilters>({ roomId: null, specialistId: null });
  const [showPast, setShowPast] = useState(false);
  const [editing, setEditing] = useState<Editing | null>(null);
  const [review, setReview] = useState<Review | null>(null);
  const [openSlotId, setOpenSlotId] = useState<string | null>(null);

  const labels = useMemo<RuleLabels>(() => {
    const services = new Map(catalogWithDeleted?.services.map((s) => [s.id, s.name]));
    const specialists = new Map(catalogWithDeleted?.specialists.map((s) => [s.id, s.full_name]));
    const rooms = new Map(catalogWithDeleted?.rooms.map((r) => [r.id, r.name]));
    return {
      service: (id) => services.get(id) ?? '…',
      specialist: (id) => specialists.get(id) ?? '…',
      room: (id) => rooms.get(id) ?? '…',
    };
  }, [catalogWithDeleted]);

  const shownRules = (rules.data ?? []).filter(
    (rule) =>
      rule.deleted_at === null &&
      (showPast || ruleState(rule, today) !== 'ended') &&
      (filters.roomId === null || rule.room_id === filters.roomId) &&
      (filters.specialistId === null || rule.specialist_id === filters.specialistId),
  );
  // Исключение называет специалиста и/или зал: с фильтром показываются те, где назван
  // выбранный.
  const filtering = filters.roomId !== null || filters.specialistId !== null;
  const shownExceptions = (exceptions.data ?? [])
    .filter(
      (exception) =>
        (showPast || exception.date_to >= today) &&
        (!filtering ||
          (filters.roomId !== null && exception.room_id === filters.roomId) ||
          (filters.specialistId !== null && exception.specialist_id === filters.specialistId)),
    )
    .sort((a, b) => a.date_from.localeCompare(b.date_from));

  function done(next: Review | null) {
    setEditing(null);
    if (next) {
      setReview(next);
    }
  }

  const loading = rules.isPending || exceptions.isPending || !catalog;
  const error = rules.error ?? exceptions.error;

  return (
    <Stack>
      <Title order={2}>Расписание</Title>
      {review && (
        <ReviewPanel review={review} onOpenSlot={setOpenSlotId} onClose={() => setReview(null)} />
      )}
      <Tabs value={tab} onChange={(value) => value && setTab(value as Tab)}>
        <Tabs.List grow>
          <Tabs.Tab value="rules">Правила ({shownRules.length})</Tabs.Tab>
          <Tabs.Tab value="exceptions">Исключения ({shownExceptions.length})</Tabs.Tab>
        </Tabs.List>
      </Tabs>
      <SlotFiltersBar filters={filters} onChange={setFilters} />
      <Group justify="space-between">
        <Switch
          label={tab === 'rules' ? 'Показывать завершённые' : 'Показывать прошедшие'}
          checked={showPast}
          onChange={(event) => setShowPast(event.currentTarget.checked)}
        />
        <Button
          leftSection={<IconPlus size={16} />}
          onClick={() => setEditing({ tab, item: null })}
          disabled={!catalog}
        >
          {tab === 'rules' ? 'Добавить правило' : 'Добавить исключение'}
        </Button>
      </Group>

      {loading && !error && <Loader />}
      {error && <Alert color="red">{error.message}</Alert>}
      {!loading && tab === 'rules' && (
        <RuleList rules={shownRules} labels={labels} today={today} onOpen={(item) => setEditing({ tab: 'rules', item })} />
      )}
      {!loading && tab === 'exceptions' && (
        <ExceptionList
          exceptions={shownExceptions}
          labels={labels}
          today={today}
          onOpen={(item) => setEditing({ tab: 'exceptions', item })}
        />
      )}

      {editing?.tab === 'rules' && catalog && (
        <RuleModal
          rule={editing.item}
          catalog={catalog}
          labels={labels}
          onDone={done}
          onClose={() => setEditing(null)}
        />
      )}
      {editing?.tab === 'exceptions' && catalog && (
        <ExceptionModal
          exception={editing.item}
          catalog={catalog}
          labels={labels}
          onDone={done}
          onClose={() => setEditing(null)}
        />
      )}
      <SlotDrawer
        slotId={openSlotId}
        now={now}
        isMobile={isMobile}
        onClose={() => setOpenSlotId(null)}
      />
    </Stack>
  );
}

/** По дням недели с понедельника, внутри дня — по времени начала. */
function RuleList({
  rules,
  labels,
  today,
  onOpen,
}: {
  rules: Schemas['ScheduleRuleOut'][];
  labels: RuleLabels;
  today: string;
  onOpen: (rule: Schemas['ScheduleRuleOut']) => void;
}) {
  if (rules.length === 0) {
    return <Text c="dimmed">Правил нет</Text>;
  }
  return (
    <Stack gap="lg">
      {WEEKDAY_TITLES.map((title, weekday) => {
        const day = rules
          .filter((rule) => rule.weekday === weekday)
          .sort((a, b) => a.start_time.localeCompare(b.start_time));
        if (day.length === 0) {
          return null;
        }
        return (
          <Stack key={title} gap="xs">
            <Text fw={600}>{title}</Text>
            {day.map((rule) => {
              const state = ruleState(rule, today);
              return (
                <UnstyledButton key={rule.id} onClick={() => onOpen(rule)}>
                  <Paper withBorder p="sm" opacity={state === 'ended' ? 0.6 : 1}>
                    <Group justify="space-between" wrap="nowrap" align="flex-start">
                      <div>
                        <Text fw={500}>
                          {formatTime(rule.start_time)}–{formatTime(rule.end_time)} ·{' '}
                          {labels.service(rule.service_id)}
                        </Text>
                        <Text size="sm" c="dimmed">
                          {labels.specialist(rule.specialist_id)} · {labels.room(rule.room_id)} ·
                          мест {rule.capacity}
                        </Text>
                        <Text size="xs" c="dimmed">
                          {formatPeriod(rule.valid_from, rule.valid_until)}
                        </Text>
                      </div>
                      {state === 'ended' && <Badge color="gray">Завершено</Badge>}
                      {state === 'future' && <Badge variant="light">Ещё не действует</Badge>}
                    </Group>
                  </Paper>
                </UnstyledButton>
              );
            })}
          </Stack>
        );
      })}
    </Stack>
  );
}

function ExceptionList({
  exceptions,
  labels,
  today,
  onOpen,
}: {
  exceptions: Schemas['ScheduleExceptionOut'][];
  labels: RuleLabels;
  today: string;
  onOpen: (exception: Schemas['ScheduleExceptionOut']) => void;
}) {
  if (exceptions.length === 0) {
    return <Text c="dimmed">Исключений нет</Text>;
  }
  return (
    <Stack gap="xs">
      {exceptions.map((exception) => {
        const past = exception.date_to < today;
        const current = !past && exception.date_from <= today;
        return (
          <UnstyledButton key={exception.id} onClick={() => onOpen(exception)}>
            <Paper withBorder p="sm" opacity={past ? 0.6 : 1}>
              <Group justify="space-between" wrap="nowrap" align="flex-start">
                <div>
                  <Text fw={500}>{formatPeriod(exception.date_from, exception.date_to)}</Text>
                  <Text size="sm">{exceptionSubject(exception, labels)}</Text>
                  {exception.reason && (
                    <Text size="sm" c="dimmed" lineClamp={2}>
                      {exception.reason}
                    </Text>
                  )}
                </div>
                {past && <Badge color="gray">Прошло</Badge>}
                {current && <Badge color="orange">Сейчас</Badge>}
              </Group>
            </Paper>
          </UnstyledButton>
        );
      })}
    </Stack>
  );
}
