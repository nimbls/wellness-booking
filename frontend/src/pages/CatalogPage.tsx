import { Alert, Card, Loader, SimpleGrid, Stack, Text, Title } from '@mantine/core';

import { useCatalog } from '../api/queries';
import { formatAmount } from '../format';

// Пока только просмотр: справочники заводятся в БД вручную, экраны управления — после
// обсуждения правил (ADR-0049).
export function CatalogPage() {
  const { data: catalog, isPending, error } = useCatalog();

  if (isPending) {
    return <Loader />;
  }
  if (error) {
    return <Alert color="red">{error.message}</Alert>;
  }

  const sections = [
    {
      title: 'Залы',
      items: catalog.rooms.map((room) => ({
        id: room.id,
        name: room.name,
        note: room.description,
      })),
    },
    {
      title: 'Специалисты',
      items: catalog.specialists.map((specialist) => ({
        id: specialist.id,
        name: specialist.full_name,
        note: specialist.phone,
      })),
    },
    {
      title: 'Услуги',
      items: catalog.services.map((service) => ({
        id: service.id,
        name: service.name,
        note: formatAmount(service.price_amount),
      })),
    },
  ];

  return (
    <Stack>
      <Title order={2}>Справочники</Title>
      <SimpleGrid cols={{ base: 1, md: 3 }}>
        {sections.map((section) => (
          <Card key={section.title} withBorder>
            <Title order={4} mb="sm">
              {section.title}
            </Title>
            {section.items.length === 0 ? (
              <Text c="dimmed">Пусто</Text>
            ) : (
              <Stack gap="xs">
                {section.items.map((item) => (
                  <div key={item.id}>
                    <Text>{item.name}</Text>
                    {item.note && (
                      <Text size="sm" c="dimmed">
                        {item.note}
                      </Text>
                    )}
                  </div>
                ))}
              </Stack>
            )}
          </Card>
        ))}
      </SimpleGrid>
    </Stack>
  );
}
