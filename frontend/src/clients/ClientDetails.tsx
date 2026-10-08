import { Anchor, Group, Stack, Text } from '@mantine/core';

import type { Schemas } from '../api/client';

/** Контакты и пометки клиента: по ним оператор решает, куда записать. */
export function ClientDetails({ client }: { client: Schemas['ClientOut'] }) {
  const notes = [
    { label: 'Причина обращения', value: client.reason_for_visit },
    { label: 'Здоровье, жалобы', value: client.health_notes },
    { label: 'Служебные пометки', value: client.internal_notes },
  ].filter((note) => note.value);

  return (
    <Stack gap="xs">
      <div>
        <Text fw={600}>{client.full_name}</Text>
        <Group gap="md">
          <Anchor href={`tel:${client.phone}`} size="sm">
            {client.phone}
          </Anchor>
          {client.email && (
            <Anchor href={`mailto:${client.email}`} size="sm">
              {client.email}
            </Anchor>
          )}
        </Group>
        {Object.entries(client.socials).map(([network, handle]) => (
          <Text key={network} size="sm" c="dimmed">
            {network}: {handle}
          </Text>
        ))}
      </div>
      {notes.map((note) => (
        <div key={note.label}>
          <Text size="sm" c="dimmed">
            {note.label}
          </Text>
          <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>
            {note.value}
          </Text>
        </div>
      ))}
    </Stack>
  );
}
