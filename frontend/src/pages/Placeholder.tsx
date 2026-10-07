import { Stack, Text, Title } from '@mantine/core';

/** Экран, который появится в следующих частях каркаса (`docs/status.md`). */
export function Placeholder({ title, next }: { title: string; next: string }) {
  return (
    <Stack>
      <Title order={2}>{title}</Title>
      <Text c="dimmed">{next}</Text>
    </Stack>
  );
}
