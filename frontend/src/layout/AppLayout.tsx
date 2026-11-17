import {
  ActionIcon,
  AppShell,
  Badge,
  Group,
  Indicator,
  NavLink,
  Stack,
  Text,
  Title,
  Tooltip,
  UnstyledButton,
} from '@mantine/core';
import { useMediaQuery } from '@mantine/hooks';
import { IconLogout } from '@tabler/icons-react';
import { useQueryClient } from '@tanstack/react-query';
import { Link, Outlet, useLocation } from 'react-router';

import type { Schemas } from '../api/client';
import { useAlerts, useMe } from '../api/queries';
import { clearToken } from '../auth/token';
import { NAV_ITEMS, type NavItem } from './navigation';

// Телефон — нижняя панель, ПК — боковая (ADR-0049). Граница — брейкпоинт `sm` Mantine.
export const MOBILE_QUERY = '(max-width: 47.99em)';

export function AppLayout() {
  const isMobile = useMediaQuery(MOBILE_QUERY) ?? false;
  const { pathname } = useLocation();
  const { data: alerts } = useAlerts();
  const { data: me } = useMe();
  const queryClient = useQueryClient();
  const items = NAV_ITEMS.filter((item) => !item.ownerOnly || me?.role === 'owner');

  function logout() {
    clearToken();
    queryClient.clear();
  }

  const isActive = (item: NavItem) =>
    item.to === '/' ? pathname === '/' : pathname.startsWith(item.to);

  return (
    <AppShell
      header={{ height: 52 }}
      navbar={{ width: 220, breakpoint: 'sm', collapsed: { mobile: true } }}
      footer={{ height: 64, collapsed: !isMobile }}
      padding="md"
    >
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Title order={4}>База здоровья</Title>
          <Tooltip label="Выйти">
            <ActionIcon variant="subtle" color="gray" onClick={logout} aria-label="Выйти">
              <IconLogout size={20} />
            </ActionIcon>
          </Tooltip>
        </Group>
      </AppShell.Header>

      <AppShell.Navbar p="xs">
        {items.map((item) => (
          <NavLink
            key={item.to}
            component={Link}
            to={item.to}
            label={item.label}
            active={isActive(item)}
            leftSection={<item.icon size={20} />}
            rightSection={<AlertBadge item={item} alerts={alerts} />}
          />
        ))}
      </AppShell.Navbar>

      <AppShell.Main>
        <Outlet />
      </AppShell.Main>

      <AppShell.Footer>
        <Group h="100%" grow gap={0}>
          {items.map((item) => (
            <BottomNavItem key={item.to} item={item} alerts={alerts} active={isActive(item)} />
          ))}
        </Group>
      </AppShell.Footer>
    </AppShell>
  );
}

interface ItemProps {
  item: NavItem;
  alerts: Schemas['AlertsOut'] | undefined;
}

function badgeOf({ item, alerts }: ItemProps) {
  if (!alerts || !item.badge) {
    return null;
  }
  const count = item.badge(alerts);
  return count > 0 ? { count, color: item.urgent?.(alerts) ? 'red' : 'blue' } : null;
}

function AlertBadge(props: ItemProps) {
  const badge = badgeOf(props);
  return badge ? (
    <Badge size="sm" circle={badge.count < 10} color={badge.color}>
      {badge.count}
    </Badge>
  ) : null;
}

function BottomNavItem({ active, ...props }: ItemProps & { active: boolean }) {
  const { item } = props;
  const badge = badgeOf(props);
  const color = active ? 'var(--mantine-primary-color-filled)' : 'var(--mantine-color-dimmed)';
  return (
    <UnstyledButton component={Link} to={item.to} h="100%" aria-current={active ? 'page' : undefined}>
      <Stack gap={2} align="center" justify="center" h="100%" c={color}>
        <Indicator
          label={badge?.count}
          color={badge?.color}
          disabled={!badge}
          size={16}
          offset={2}
        >
          <item.icon size={24} />
        </Indicator>
        <Text size="xs" c={color}>
          {item.label}
        </Text>
      </Stack>
    </UnstyledButton>
  );
}
