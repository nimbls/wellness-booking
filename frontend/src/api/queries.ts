import { useQuery } from '@tanstack/react-query';

import { api, unwrap } from './client';

export const queryKeys = {
  alerts: ['alerts'] as const,
  catalog: ['catalog'] as const,
};

/** Счётчики для значков навигации (ADR-0048); обновляются раз в минуту. */
export function useAlerts() {
  return useQuery({
    queryKey: queryKeys.alerts,
    queryFn: () => unwrap(api.GET('/api/v1/alerts')),
    refetchInterval: 60_000,
  });
}

/** Справочники меняются редко — без повторных запросов пять минут. */
export function useCatalog() {
  return useQuery({
    queryKey: queryKeys.catalog,
    queryFn: () => unwrap(api.GET('/api/v1/catalog')),
    staleTime: 5 * 60_000,
  });
}
