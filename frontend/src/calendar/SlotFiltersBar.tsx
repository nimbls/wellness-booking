import {
  type ComboboxParsedItem,
  defaultOptionsFilter,
  Group,
  Select,
  Stack,
  Text,
} from '@mantine/core';
import { useRef, useState } from 'react';

import { type SlotFilters, useCatalog } from '../api/queries';
import { allowedByCatalog, isAllowedChoice } from './catalogNarrowing';

interface SlotFiltersBarProps {
  filters: SlotFilters;
  onChange: (filters: SlotFilters) => void;
  /** Выбор услуги — только в подборе занятия под заявку; без `onServiceChange` его нет. */
  serviceId?: string | null;
  onServiceChange?: (serviceId: string | null) => void;
}

/** Фильтр по залу и специалисту (ADR-0049), в подборе по заявке — и по услуге. Списки
 * сужены по связям справочника; последний вариант каждого списка раскрывает его целиком
 * (ADR-0057). */
export function SlotFiltersBar({
  filters,
  onChange,
  serviceId = null,
  onServiceChange,
}: SlotFiltersBarProps) {
  const { data: catalog } = useCatalog();
  const choice = { serviceId, ...filters };
  const allowed = catalog
    ? allowedByCatalog(catalog, choice)
    : { services: new Set<string>(), rooms: new Set<string>(), specialists: new Set<string>() };
  const services =
    catalog?.services.map((service) => ({ value: service.id, label: service.name })) ?? [];
  const rooms = catalog?.rooms.map((room) => ({ value: room.id, label: room.name })) ?? [];
  const specialists =
    catalog?.specialists.map((specialist) => ({
      value: specialist.id,
      label: specialist.full_name,
    })) ?? [];

  return (
    <Stack gap="xs">
      {onServiceChange && (
        <NarrowedSelect
          placeholder="Все услуги"
          label="Услуга"
          items={services}
          allowed={allowed.services}
          value={serviceId}
          onChange={onServiceChange}
        />
      )}
      <Group grow gap="xs">
        <NarrowedSelect
          placeholder="Все залы"
          label="Зал"
          items={rooms}
          allowed={allowed.rooms}
          value={filters.roomId}
          onChange={(roomId) => onChange({ ...filters, roomId })}
        />
        <NarrowedSelect
          placeholder="Все специалисты"
          label="Специалист"
          items={specialists}
          allowed={allowed.specialists}
          value={filters.specialistId}
          onChange={(specialistId) => onChange({ ...filters, specialistId })}
          searchable
        />
      </Group>
      {/* Выбранное не сбрасывается и без пары в справочнике: пожелания заявки оператор
          видит как есть. */}
      {catalog && !isAllowedChoice(allowed, choice) && (
        <Text size="sm" c="orange">
          Такого сочетания нет в справочнике — занятий под него может не быть
        </Text>
      )}
    </Stack>
  );
}

// Служебный вариант в конце списка — переключает полный список, значением не становится.
const TOGGLE = '__toggle_all__';

interface NarrowedSelectProps {
  label: string;
  placeholder: string;
  items: { value: string; label: string }[];
  allowed: Set<string>;
  value: string | null;
  onChange: (value: string | null) => void;
  searchable?: boolean;
}

/** Подходящие варианты и уже выбранный, последним — «Показать всё». В полном списке
 * неподходящие — отдельной приглушённой группой, последним — «Только подходящие». */
function NarrowedSelect({
  label,
  placeholder,
  items,
  allowed,
  value,
  onChange,
  searchable,
}: NarrowedSelectProps) {
  const [showAll, setShowAll] = useState(false);
  const [opened, setOpened] = useState(false);
  // Выбор переключателя закрывает список следом за `onChange` — его оставляем открытым.
  const keepOpen = useRef(false);
  const shown = items.filter((item) => allowed.has(item.value) || item.value === value);
  const hasHidden = shown.length < items.length;
  const data = showAll
    ? [
        { group: 'Подходят', items: items.filter((item) => allowed.has(item.value)) },
        { group: 'Не подходят', items: items.filter((item) => !allowed.has(item.value)) },
      ].filter((group) => group.items.length > 0)
    : shown;
  const toggle = showAll
    ? [{ value: TOGGLE, label: 'Только подходящие' }]
    : hasHidden
      ? [{ value: TOGGLE, label: 'Показать всё' }]
      : [];

  function change(next: string | null) {
    if (next === TOGGLE) {
      keepOpen.current = true;
      setShowAll(!showAll);
      return;
    }
    onChange(next);
  }

  return (
    <Select
      placeholder={placeholder}
      aria-label={label}
      data={[...data, ...toggle]}
      value={value}
      onChange={change}
      dropdownOpened={opened}
      onDropdownOpen={() => setOpened(true)}
      onDropdownClose={() => {
        if (keepOpen.current) {
          keepOpen.current = false;
          return;
        }
        setOpened(false);
      }}
      // Переключатель не отсеивается поиском и остаётся последним.
      filter={({ options, search, limit }) => [
        ...(defaultOptionsFilter({
          options: options.filter((option) => !('value' in option) || option.value !== TOGGLE),
          search,
          limit,
        }) as ComboboxParsedItem<string>[]),
        ...options.filter((option) => 'value' in option && option.value === TOGGLE),
      ]}
      renderOption={({ option }) =>
        option.value === TOGGLE ? (
          <Text size="sm" c="blue">
            {option.label}
          </Text>
        ) : (
          <Text size="sm" c={allowed.has(option.value) ? undefined : 'dimmed'}>
            {option.label}
          </Text>
        )
      }
      clearable
      searchable={searchable}
    />
  );
}
