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
import { IconPlus } from '@tabler/icons-react';
import { useState } from 'react';

import type { Schemas } from '../api/client';
import { useCatalog } from '../api/queries';
import { formatAmount } from '../format';
import { RoomModal } from './RoomModal';
import { ServiceModal } from './ServiceModal';
import { SpecialistModal } from './SpecialistModal';
import { byName } from './sort';

export type Section = 'specialists' | 'rooms' | 'services';

/** Открытая форма: `item === null` — новая запись. */
type Editing =
  | { section: 'specialists'; item: Schemas['SpecialistOut'] | null }
  | { section: 'rooms'; item: Schemas['RoomOut'] | null }
  | { section: 'services'; item: Schemas['ServiceOut'] | null };

interface Row {
  id: string;
  name: string;
  note: string | null;
  /** Связанные записи — имена из других справочников (ADR-0031). */
  links: string[];
  /** Чего не хватает, чтобы ставить запись в расписание. */
  missing: string | null;
}

const TAB_LABELS: Record<Section, string> = {
  specialists: 'Специалисты',
  rooms: 'Залы',
  services: 'Услуги',
};

const ADD_LABELS: Record<Section, string> = {
  specialists: 'Добавить специалиста',
  rooms: 'Добавить зал',
  services: 'Добавить услугу',
};

interface CatalogPageProps {
  title: string;
  /** Разделы справочника на экране; больше одного — вкладки. */
  sections: [Section, ...Section[]];
}

/** Залы, специалисты, услуги и связи между ними (ADR-0053). Связи ставятся в карточке
 * специалиста: он — общая сторона обеих связей. */
export function CatalogPage({ title, sections }: CatalogPageProps) {
  const { data: catalog, isPending, error } = useCatalog();
  const [section, setSection] = useState<Section>(sections[0]);
  const [editing, setEditing] = useState<Editing | null>(null);

  if (isPending) {
    return <Loader />;
  }
  if (error) {
    return <Alert color="red">{error.message}</Alert>;
  }

  const loaded = catalog;
  const rows = buildRows(loaded);

  function open(target: Section, id: string | null) {
    if (target === 'specialists') {
      setEditing({ section: target, item: loaded.specialists.find((s) => s.id === id) ?? null });
    } else if (target === 'rooms') {
      setEditing({ section: target, item: loaded.rooms.find((r) => r.id === id) ?? null });
    } else {
      setEditing({ section: target, item: loaded.services.find((s) => s.id === id) ?? null });
    }
  }

  const close = () => setEditing(null);

  return (
    <Stack>
      <Title order={2}>{title}</Title>
      {sections.length > 1 && (
        <Tabs value={section} onChange={(value) => value && setSection(value as Section)}>
          <Tabs.List grow>
            {sections.map((s) => (
              <Tabs.Tab key={s} value={s}>
                {TAB_LABELS[s]} ({catalog[s].length})
              </Tabs.Tab>
            ))}
          </Tabs.List>
        </Tabs>
      )}

      <Group justify="flex-end">
        <Button leftSection={<IconPlus size={16} />} onClick={() => open(section, null)}>
          {ADD_LABELS[section]}
        </Button>
      </Group>

      {rows[section].length === 0 ? (
        <Text c="dimmed">Пусто</Text>
      ) : (
        <Stack gap="xs">
          {rows[section].map((row) => (
            <UnstyledButton key={row.id} onClick={() => open(section, row.id)}>
              <Paper withBorder p="sm">
                <Text fw={500}>{row.name}</Text>
                {row.note && (
                  <Text size="sm" c="dimmed">
                    {row.note}
                  </Text>
                )}
                {row.links.length > 0 && (
                  <Group gap={4} mt={6}>
                    {row.links.map((link) => (
                      <Badge key={link} variant="light" size="sm" tt="none">
                        {link}
                      </Badge>
                    ))}
                  </Group>
                )}
                {row.missing && (
                  <Text size="xs" c="orange" mt={6}>
                    {row.missing}
                  </Text>
                )}
              </Paper>
            </UnstyledButton>
          ))}
        </Stack>
      )}

      {editing?.section === 'specialists' && (
        <SpecialistModal specialist={editing.item} catalog={catalog} onClose={close} />
      )}
      {editing?.section === 'rooms' && <RoomModal room={editing.item} onClose={close} />}
      {editing?.section === 'services' && <ServiceModal service={editing.item} onClose={close} />}
    </Stack>
  );
}

function buildRows(catalog: Schemas['CatalogOut']): Record<Section, Row[]> {
  const roomNames = new Map(catalog.rooms.map((r) => [r.id, r.name]));
  const specialistNames = new Map(catalog.specialists.map((s) => [s.id, s.full_name]));
  const serviceNames = new Map(catalog.services.map((s) => [s.id, s.name]));
  const names = (ids: string[], from: Map<string, string>) =>
    ids.flatMap((id) => from.get(id) ?? []).sort((a, b) => a.localeCompare(b, 'ru'));

  const specialists = [...catalog.specialists].sort(byName((s) => s.full_name)).map((s) => {
    const services = names(
      catalog.specialist_services.filter((l) => l.specialist_id === s.id).map((l) => l.service_id),
      serviceNames,
    );
    const rooms = names(
      catalog.room_specialists.filter((l) => l.specialist_id === s.id).map((l) => l.room_id),
      roomNames,
    );
    const lacks = [services.length === 0 && 'услуг', rooms.length === 0 && 'залов'].filter(Boolean);
    return {
      id: s.id,
      name: s.full_name,
      note: s.phone,
      links: [...services, ...rooms],
      missing:
        lacks.length > 0 ? `Нет ${lacks.join(' и ')} — в расписание не поставить` : null,
    };
  });

  const rooms = [...catalog.rooms].sort(byName((r) => r.name)).map((r) => {
    const linked = names(
      catalog.room_specialists.filter((l) => l.room_id === r.id).map((l) => l.specialist_id),
      specialistNames,
    );
    return {
      id: r.id,
      name: r.name,
      note: r.description,
      links: linked,
      missing: linked.length === 0 ? 'Нет специалистов' : null,
    };
  });

  const services = [...catalog.services].sort(byName((s) => s.name)).map((s) => {
    const linked = names(
      catalog.specialist_services.filter((l) => l.service_id === s.id).map((l) => l.specialist_id),
      specialistNames,
    );
    return {
      id: s.id,
      name: s.name,
      note: formatAmount(s.price_amount),
      links: linked,
      missing: linked.length === 0 ? 'Никто не оказывает' : null,
    };
  });

  return { specialists, rooms, services };
}
