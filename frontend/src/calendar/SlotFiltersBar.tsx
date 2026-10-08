import { Button, Group, Select, Stack, Text } from '@mantine/core';
import { useState } from 'react';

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
 * сужены по связям справочника, «Показать всё» раскрывает их целиком (ADR-0057). */
export function SlotFiltersBar({
  filters,
  onChange,
  serviceId = null,
  onServiceChange,
}: SlotFiltersBarProps) {
  const { data: catalog } = useCatalog();
  const [showAll, setShowAll] = useState(false);
  const choice = { serviceId, ...filters };
  const allowed = catalog
    ? allowedByCatalog(catalog, choice)
    : { services: new Set<string>(), rooms: new Set<string>(), specialists: new Set<string>() };
  const services = onServiceChange
    ? (catalog?.services.map((service) => ({ value: service.id, label: service.name })) ?? [])
    : [];
  const rooms = catalog?.rooms.map((room) => ({ value: room.id, label: room.name })) ?? [];
  const specialists =
    catalog?.specialists.map((specialist) => ({
      value: specialist.id,
      label: specialist.full_name,
    })) ?? [];
  const hasHidden =
    services.some((item) => !allowed.services.has(item.value)) ||
    rooms.some((item) => !allowed.rooms.has(item.value)) ||
    specialists.some((item) => !allowed.specialists.has(item.value));

  return (
    <Stack gap="xs">
      {onServiceChange && (
        <NarrowedSelect
          placeholder="Все услуги"
          label="Услуга"
          items={services}
          allowed={allowed.services}
          showAll={showAll}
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
          showAll={showAll}
          value={filters.roomId}
          onChange={(roomId) => onChange({ ...filters, roomId })}
        />
        <NarrowedSelect
          placeholder="Все специалисты"
          label="Специалист"
          items={specialists}
          allowed={allowed.specialists}
          showAll={showAll}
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
      {(showAll || hasHidden) && (
        <Group justify="flex-end">
          <Button variant="subtle" size="xs" onClick={() => setShowAll(!showAll)}>
            {showAll ? 'Только подходящие' : 'Показать всё'}
          </Button>
        </Group>
      )}
    </Stack>
  );
}

interface NarrowedSelectProps {
  label: string;
  placeholder: string;
  items: { value: string; label: string }[];
  allowed: Set<string>;
  showAll: boolean;
  value: string | null;
  onChange: (value: string | null) => void;
  searchable?: boolean;
}

/** Подходящие варианты и уже выбранный; с `showAll` — все, неподходящие отдельной
 * приглушённой группой. */
function NarrowedSelect({
  label,
  placeholder,
  items,
  allowed,
  showAll,
  value,
  onChange,
  searchable,
}: NarrowedSelectProps) {
  const data = showAll
    ? [
        { group: 'Подходят', items: items.filter((item) => allowed.has(item.value)) },
        { group: 'Не подходят', items: items.filter((item) => !allowed.has(item.value)) },
      ].filter((group) => group.items.length > 0)
    : items.filter((item) => allowed.has(item.value) || item.value === value);

  return (
    <Select
      placeholder={placeholder}
      aria-label={label}
      data={data}
      value={value}
      onChange={onChange}
      renderOption={({ option }) => (
        <Text size="sm" c={allowed.has(option.value) ? undefined : 'dimmed'}>
          {option.label}
        </Text>
      )}
      clearable
      searchable={searchable}
    />
  );
}
