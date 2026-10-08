import { Group, Select } from '@mantine/core';

import { type SlotFilters, useCatalog } from '../api/queries';

interface SlotFiltersBarProps {
  filters: SlotFilters;
  onChange: (filters: SlotFilters) => void;
}

/** Фильтр календаря по залу и специалисту (ADR-0049). */
export function SlotFiltersBar({ filters, onChange }: SlotFiltersBarProps) {
  const { data: catalog } = useCatalog();
  const rooms = catalog?.rooms.map((room) => ({ value: room.id, label: room.name })) ?? [];
  const specialists =
    catalog?.specialists.map((specialist) => ({
      value: specialist.id,
      label: specialist.full_name,
    })) ?? [];

  return (
    <Group grow gap="xs">
      <Select
        placeholder="Все залы"
        aria-label="Зал"
        data={rooms}
        value={filters.roomId}
        onChange={(roomId) => onChange({ ...filters, roomId })}
        clearable
      />
      <Select
        placeholder="Все специалисты"
        aria-label="Специалист"
        data={specialists}
        value={filters.specialistId}
        onChange={(specialistId) => onChange({ ...filters, specialistId })}
        clearable
        searchable
      />
    </Group>
  );
}
