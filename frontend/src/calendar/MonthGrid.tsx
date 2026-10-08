import { Box, Group, SimpleGrid, Text, UnstyledButton } from '@mantine/core';
import type { Dayjs } from 'dayjs';

import { dayKey, WEEKDAY_NAMES } from './dates';

export interface DayMarks {
  hasSlots: boolean;
  /** Брони `needs_attention` или не отмеченные (ADR-0048). */
  hasProblem: boolean;
}

interface MonthGridProps {
  weeks: Dayjs[][];
  month: Dayjs;
  today: string;
  selected: string;
  marks: Map<string, DayMarks>;
  onSelect: (day: string) => void;
}

/** Неделя — строка, дни соседних месяцев приглушены, текущая неделя и сегодня выделены
 * (ADR-0049). */
export function MonthGrid({ weeks, month, today, selected, marks, onSelect }: MonthGridProps) {
  return (
    <Box>
      <SimpleGrid cols={7} spacing={0}>
        {WEEKDAY_NAMES.map((name, index) => (
          <Text key={name} size="xs" c={index >= 5 ? 'red.7' : 'dimmed'} ta="center" py={4}>
            {name}
          </Text>
        ))}
      </SimpleGrid>
      {weeks.map((week) => {
        const isCurrentWeek = week.some((day) => dayKey(day) === today);
        return (
          <SimpleGrid
            key={dayKey(week[0] ?? month)}
            cols={7}
            spacing={0}
            bg={isCurrentWeek ? 'var(--mantine-primary-color-light)' : undefined}
            style={{ borderRadius: 'var(--mantine-radius-md)' }}
          >
            {week.map((day) => (
              <DayCell
                key={dayKey(day)}
                day={day}
                outside={!day.isSame(month, 'month')}
                isToday={dayKey(day) === today}
                isSelected={dayKey(day) === selected}
                marks={marks.get(dayKey(day))}
                onSelect={onSelect}
              />
            ))}
          </SimpleGrid>
        );
      })}
    </Box>
  );
}

interface DayCellProps {
  day: Dayjs;
  outside: boolean;
  isToday: boolean;
  isSelected: boolean;
  marks: DayMarks | undefined;
  onSelect: (day: string) => void;
}

function DayCell({ day, outside, isToday, isSelected, marks, onSelect }: DayCellProps) {
  return (
    <UnstyledButton
      onClick={() => onSelect(dayKey(day))}
      aria-label={day.format('D MMMM')}
      aria-pressed={isSelected}
      py={6}
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: 2,
        borderRadius: 'var(--mantine-radius-md)',
        outline: isSelected ? '2px solid var(--mantine-primary-color-filled)' : undefined,
        outlineOffset: -2,
      }}
    >
      <Text
        size="sm"
        fw={isToday ? 700 : 400}
        c={isToday ? 'white' : outside ? 'dimmed' : undefined}
        bg={isToday ? 'var(--mantine-primary-color-filled)' : undefined}
        w={28}
        h={28}
        ta="center"
        lh="28px"
        style={{ borderRadius: '50%', opacity: outside && !isToday ? 0.6 : 1 }}
      >
        {day.date()}
      </Text>
      <Group gap={3} h={6}>
        {marks?.hasSlots && <Dot color="var(--mantine-color-dimmed)" />}
        {marks?.hasProblem && <Dot color="var(--mantine-color-red-filled)" />}
      </Group>
    </UnstyledButton>
  );
}

function Dot({ color }: { color: string }) {
  return <Box w={6} h={6} bg={color} style={{ borderRadius: '50%' }} />;
}
