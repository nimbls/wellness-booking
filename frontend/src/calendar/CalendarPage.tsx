import { ActionIcon, Button, Grid, Group, Stack, Text, Title } from '@mantine/core';
import { useMediaQuery } from '@mantine/hooks';
import { IconChevronLeft, IconChevronRight } from '@tabler/icons-react';
import dayjs from 'dayjs';
import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router';

import { type SlotFilters, useSlots } from '../api/queries';
import { MOBILE_QUERY } from '../layout/AppLayout';
import { dayKey, monthWeeks, weekDays } from './dates';
import { type DayMarks, MonthGrid } from './MonthGrid';
import { NowBlock } from './NowBlock';
import { SlotDrawer } from './SlotDrawer';
import { SlotFiltersBar } from './SlotFiltersBar';
import { SlotRow } from './SlotRow';
import { useNow } from './useNow';

// День, фильтры и открытый слот — в адресе: «назад» и обновление страницы их сохраняют.
const PARAM = { date: 'date', room: 'room', specialist: 'specialist', slot: 'slot' } as const;
const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

/** Главный экран: «Сейчас», месяц, список выбранного дня, фильтры (ADR-0049). */
export function CalendarPage() {
  const isMobile = useMediaQuery(MOBILE_QUERY) ?? false;
  const now = useNow();
  const today = dayKey(dayjs(now));
  const [params, setParams] = useSearchParams();
  // На телефоне месяц свёрнут в неделю выбранного дня (ADR-0049).
  const [monthOpen, setMonthOpen] = useState(false);
  const showWeek = isMobile && !monthOpen;

  const selectedParam = params.get(PARAM.date);
  const selected =
    selectedParam && DATE_PATTERN.test(selectedParam) && dayjs(selectedParam).isValid()
      ? selectedParam
      : today;
  const selectedDay = dayjs(selected);
  const filters: SlotFilters = {
    roomId: params.get(PARAM.room),
    specialistId: params.get(PARAM.specialist),
  };
  const openSlotId = params.get(PARAM.slot);

  function update(changes: Partial<Record<keyof typeof PARAM, string | null>>) {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        for (const [key, value] of Object.entries(changes)) {
          const name = PARAM[key as keyof typeof PARAM];
          if (value) {
            next.set(name, value);
          } else {
            next.delete(name);
          }
        }
        return next;
      },
      // Открытие слота — шаг, который «назад» должен закрыть; остальное заменяет адрес.
      { replace: !('slot' in changes && changes.slot) },
    );
  }

  const weeks = showWeek ? [weekDays(selectedDay)] : monthWeeks(selectedDay);
  const firstDay = weeks[0]?.[0] ?? selectedDay;
  const lastDay = weeks.at(-1)?.at(-1) ?? selectedDay;
  const { data: slots } = useSlots(dayKey(firstDay), dayKey(lastDay), filters);

  const marks = useMemo(() => {
    const byDay = new Map<string, DayMarks>();
    for (const slot of slots ?? []) {
      const key = dayKey(slot.starts_at);
      const day = byDay.get(key) ?? { hasSlots: false, hasProblem: false };
      day.hasSlots ||= slot.status === 'active';
      day.hasProblem ||= slot.needs_attention > 0 || slot.unmarked > 0;
      byDay.set(key, day);
    }
    return byDay;
  }, [slots]);

  const daySlots = (slots ?? []).filter((slot) => dayKey(slot.starts_at) === selected);
  const step = showWeek ? 'week' : 'month';

  const calendar = (
    <Stack gap="sm">
      <Group justify="space-between" wrap="nowrap">
        <Group gap={4} wrap="nowrap">
          <ActionIcon
            variant="subtle"
            aria-label="Назад"
            onClick={() => update({ date: dayKey(selectedDay.subtract(1, step)) })}
          >
            <IconChevronLeft size={20} />
          </ActionIcon>
          <Text fw={600} tt="capitalize" miw={130} ta="center">
            {selectedDay.format('MMMM YYYY')}
          </Text>
          <ActionIcon
            variant="subtle"
            aria-label="Вперёд"
            onClick={() => update({ date: dayKey(selectedDay.add(1, step)) })}
          >
            <IconChevronRight size={20} />
          </ActionIcon>
        </Group>
        <Group gap={4} wrap="nowrap">
          {isMobile && (
            <Button size="compact-sm" variant="subtle" onClick={() => setMonthOpen((v) => !v)}>
              {monthOpen ? 'Неделя' : 'Месяц'}
            </Button>
          )}
          <Button
            size="compact-sm"
            variant="light"
            disabled={selected === today}
            onClick={() => update({ date: null })}
          >
            Сегодня
          </Button>
        </Group>
      </Group>
      <MonthGrid
        weeks={weeks}
        month={selectedDay}
        today={today}
        selected={selected}
        marks={marks}
        onSelect={(day) => update({ date: day === today ? null : day })}
      />
      <SlotFiltersBar
        filters={filters}
        onChange={(next) => update({ room: next.roomId, specialist: next.specialistId })}
      />
    </Stack>
  );

  const dayList = (
    <Stack gap="xs">
      <Title order={3}>
        {selected === today ? 'Сегодня' : selectedDay.format('dddd, D MMMM')}
      </Title>
      {slots && daySlots.length === 0 && <Text c="dimmed">Занятий нет</Text>}
      {daySlots.map((slot) => (
        <SlotRow
          key={slot.id}
          slot={slot}
          now={now}
          onOpen={(slotId) => update({ slot: slotId })}
        />
      ))}
    </Stack>
  );

  const nowBlock = <NowBlock filters={filters} now={now} />;

  return (
    <>
      {isMobile ? (
        <Stack gap="lg">
          {nowBlock}
          {calendar}
          {dayList}
        </Stack>
      ) : (
        <Grid gap="xl">
          <Grid.Col span={5}>
            <Stack gap="lg">
              {calendar}
              {nowBlock}
            </Stack>
          </Grid.Col>
          <Grid.Col span={7}>{dayList}</Grid.Col>
        </Grid>
      )}
      <SlotDrawer
        slotId={openSlotId}
        now={now}
        isMobile={isMobile}
        onClose={() => update({ slot: null })}
      />
    </>
  );
}
