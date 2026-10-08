import {
  Alert,
  Badge,
  Button,
  Group,
  Loader,
  Paper,
  Stack,
  Tabs,
  Text,
  Title,
  UnstyledButton,
} from '@mantine/core';
import { DatePickerInput, type DatesRangeValue } from '@mantine/dates';
import { useMediaQuery } from '@mantine/hooks';
import dayjs from 'dayjs';
import { useState } from 'react';
import { useSearchParams } from 'react-router';

import type { Schemas } from '../api/client';
import { useInquiries } from '../api/queries';
import { dayKey } from '../calendar/dates';
import { MOBILE_QUERY } from '../layout/AppLayout';
import { InquiryDrawer } from './InquiryDrawer';
import { INQUIRY_STATUS, OPEN_INQUIRY_STATUSES, useInquiryWishes } from './labels';
import { NewInquiryModal } from './NewInquiryModal';

// Открытая заявка, вкладка и период — в адресе, как слот в календаре: «назад» закрывает
// заявку, а ссылка открывает тот же список.
const PARAM_INQUIRY = 'inquiry';
const PARAM_TAB = 'tab';
const PARAM_FROM = 'from';
const PARAM_TO = 'to';

const TABS = {
  open: { label: 'К разбору', statuses: OPEN_INQUIRY_STATUSES, empty: 'Необработанных заявок нет' },
  booked: { label: 'Записан', statuses: ['booked'], empty: 'Записанных заявок за период нет' },
  rejected: { label: 'Отказ', statuses: ['rejected'], empty: 'Отказов за период нет' },
  all: {
    label: 'Все',
    statuses: ['new', 'overdue', 'booked', 'rejected'],
    empty: 'Заявок за период нет',
  },
} satisfies Record<string, { label: string; statuses: Schemas['InquiryStatus'][]; empty: string }>;

type Tab = keyof typeof TABS;

// Разобранных заявок с каждым днём больше — по умолчанию последние 30 дней. Необработанные
// показываются все: старую заявку нельзя потерять за краем периода.
const DEFAULT_PERIOD_DAYS = 30;

function isTab(value: string | null): value is Tab {
  return value !== null && value in TABS;
}

function lastDays(days: number): [string, string] {
  const today = dayjs();
  return [dayKey(today.subtract(days - 1, 'day')), dayKey(today)];
}

function defaultPeriod(tab: Tab): [string | null, string | null] {
  return tab === 'open' ? [null, null] : lastDays(DEFAULT_PERIOD_DAYS);
}

const PERIOD_PRESETS = [
  { label: 'Сегодня', value: lastDays(1) },
  { label: '7 дней', value: lastDays(7) },
  { label: '30 дней', value: lastDays(30) },
  { label: '90 дней', value: lastDays(90) },
];

/** Заявки по статусам и периоду создания, сначала самые старые; вкладка «К разбору» —
 * `new` и `overdue`, по ним бронь или отказ (ADR-0049, ADR-0056). Заявку, принятую по
 * телефону, оператор вносит сам (ADR-0059). */
export function InquiriesPage() {
  const isMobile = useMediaQuery(MOBILE_QUERY) ?? false;
  const [params, setParams] = useSearchParams();
  const tabParam = params.get(PARAM_TAB);
  const tab: Tab = isTab(tabParam) ? tabParam : 'open';
  const dateFrom = params.get(PARAM_FROM);
  const dateTo = params.get(PARAM_TO);
  // Выбран только первый день диапазона — запрос ждёт второго.
  const [draft, setDraft] = useState<DatesRangeValue<string> | null>(null);
  const [creating, setCreating] = useState(false);
  const {
    data: inquiries,
    isPending,
    error,
  } = useInquiries({ statuses: TABS[tab].statuses, dateFrom, dateTo });
  const openId = params.get(PARAM_INQUIRY);
  // Разобранная заявка пропадает из списка «К разбору» — карточка закрывается вместе с ней.
  const open = inquiries?.find((inquiry) => inquiry.id === openId) ?? null;

  function update(changes: Record<string, string | null>, replace: boolean) {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        for (const [key, value] of Object.entries(changes)) {
          if (value === null) {
            next.delete(key);
          } else {
            next.set(key, value);
          }
        }
        return next;
      },
      { replace },
    );
  }

  function changeTab(value: string | null) {
    if (!isTab(value)) {
      return;
    }
    const [from, to] = defaultPeriod(value);
    setDraft(null);
    update(
      { [PARAM_TAB]: value === 'open' ? null : value, [PARAM_FROM]: from, [PARAM_TO]: to },
      true,
    );
  }

  function changePeriod(value: DatesRangeValue<string>) {
    const [from, to] = value;
    if (from !== null && to === null) {
      setDraft(value);
      return;
    }
    setDraft(null);
    update({ [PARAM_FROM]: from, [PARAM_TO]: to }, true);
  }

  function openInquiry(inquiryId: string) {
    update({ [PARAM_INQUIRY]: inquiryId }, false);
  }

  function close() {
    update({ [PARAM_INQUIRY]: null }, true);
  }

  // Новая заявка — `new`: она во вкладке «К разбору» без периода, там и открывается.
  function openCreated(inquiryId: string) {
    setCreating(false);
    setDraft(null);
    update(
      { [PARAM_TAB]: null, [PARAM_FROM]: null, [PARAM_TO]: null, [PARAM_INQUIRY]: inquiryId },
      false,
    );
  }

  const overdue = inquiries?.filter((inquiry) => inquiry.status === 'overdue').length ?? 0;

  return (
    <Stack>
      <Group justify="space-between" align="baseline">
        <Title order={2}>Заявки</Title>
        <Group gap="md" align="baseline">
          {overdue > 0 && (
            <Text c="red" size="sm">
              Просрочено: {overdue}
            </Text>
          )}
          <Button variant="light" onClick={() => setCreating(true)}>
            Новая заявка
          </Button>
        </Group>
      </Group>
      <Tabs value={tab} onChange={changeTab}>
        <Tabs.List>
          {Object.entries(TABS).map(([value, { label }]) => (
            <Tabs.Tab key={value} value={value}>
              {label}
            </Tabs.Tab>
          ))}
        </Tabs.List>
      </Tabs>
      <DatePickerInput
        type="range"
        label="Создана"
        placeholder="За всё время"
        valueFormat="D MMM YYYY"
        value={draft ?? [dateFrom, dateTo]}
        onChange={changePeriod}
        onDropdownClose={() => setDraft(null)}
        presets={PERIOD_PRESETS}
        maxDate={dayKey(dayjs())}
        allowSingleDateInRange
        clearable
        w={isMobile ? '100%' : 280}
      />
      {isPending && <Loader />}
      {error && <Alert color="red">{error.message}</Alert>}
      {inquiries?.length === 0 && <Text c="dimmed">{TABS[tab].empty}</Text>}
      {inquiries?.map((inquiry) => (
        <InquiryRow key={inquiry.id} inquiry={inquiry} onOpen={openInquiry} />
      ))}
      {creating && <NewInquiryModal onClose={() => setCreating(false)} onCreated={openCreated} />}
      <InquiryDrawer inquiry={open} isMobile={isMobile} onClose={close} />
    </Stack>
  );
}

interface InquiryRowProps {
  inquiry: Schemas['InquiryEntryOut'];
  onOpen: (inquiryId: string) => void;
}

/** Заявка в списке: клиент, когда оставлена, пожелания, комментарий и кто принял. */
function InquiryRow({ inquiry, onOpen }: InquiryRowProps) {
  const wishes = useInquiryWishes()(inquiry);
  const status = INQUIRY_STATUS[inquiry.status];
  const client = inquiry.client;

  return (
    <UnstyledButton onClick={() => onOpen(inquiry.id)} w="100%">
      <Paper
        withBorder
        p="sm"
        style={{ borderLeft: `4px solid var(--mantine-color-${status.color}-filled)` }}
      >
        <Group justify="space-between" wrap="nowrap" align="flex-start">
          <div style={{ minWidth: 0 }}>
            <Text fw={600} truncate>
              {client?.full_name ?? 'Клиент удалён'}
            </Text>
            {client && (
              <Text size="sm" c="dimmed">
                {client.phone}
              </Text>
            )}
          </div>
          <Stack gap={4} align="flex-end">
            <Badge color={status.color} variant="light">
              {status.label}
            </Badge>
            <Text size="xs" c="dimmed" style={{ whiteSpace: 'nowrap' }}>
              {dayjs(inquiry.created_at).format('D MMM, HH:mm')}
            </Text>
          </Stack>
        </Group>
        {wishes.length > 0 && (
          <Text size="sm" mt={4}>
            {wishes.map((wish) => wish.value).join(' · ')}
          </Text>
        )}
        {inquiry.comment && (
          <Text size="sm" c="dimmed" mt={4} lineClamp={2}>
            {inquiry.comment}
          </Text>
        )}
        {inquiry.created_by_operator && (
          <Text size="xs" c="dimmed" mt={4}>
            Принял: {inquiry.created_by_operator.full_name}
          </Text>
        )}
      </Paper>
    </UnstyledButton>
  );
}
