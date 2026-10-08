import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api, unwrap } from './client';

export interface SlotFilters {
  roomId: string | null;
  specialistId: string | null;
}

export const queryKeys = {
  alerts: ['alerts'] as const,
  catalog: ['catalog'] as const,
  slots: ['slots'] as const,
  slotList: (dateFrom: string, dateTo: string, filters: SlotFilters) =>
    ['slots', 'list', dateFrom, dateTo, filters.roomId, filters.specialistId] as const,
  slot: (slotId: string) => ['slots', 'one', slotId] as const,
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

/** Слоты с местными датами центра `dateFrom`–`dateTo` включительно, со счётчиками броней.
 * Брони меняют другие операторы — обновление раз в минуту. */
export function useSlots(dateFrom: string, dateTo: string, filters: SlotFilters) {
  return useQuery({
    queryKey: queryKeys.slotList(dateFrom, dateTo, filters),
    queryFn: () =>
      unwrap(
        api.GET('/api/v1/slots', {
          params: {
            query: {
              date_from: dateFrom,
              date_to: dateTo,
              room_id: filters.roomId,
              specialist_id: filters.specialistId,
            },
          },
        }),
      ),
    refetchInterval: 60_000,
    placeholderData: (previous) => previous,
  });
}

/** Слот с бронями и краткими клиентами. */
export function useSlot(slotId: string | null) {
  return useQuery({
    queryKey: queryKeys.slot(slotId ?? ''),
    queryFn: () =>
      unwrap(api.GET('/api/v1/slots/{slot_id}', { params: { path: { slot_id: slotId ?? '' } } })),
    enabled: slotId !== null,
    refetchInterval: 60_000,
  });
}

/** После отметки меняются брони слота, счётчики в календаре и значки навигации. */
function useInvalidateBookings() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.slots }),
      queryClient.invalidateQueries({ queryKey: queryKeys.alerts }),
    ]);
}

export function useMarkVisit() {
  const invalidate = useInvalidateBookings();
  return useMutation({
    mutationFn: (bookingId: string) =>
      unwrap(
        api.POST('/api/v1/bookings/{booking_id}/visit', {
          params: { path: { booking_id: bookingId } },
        }),
      ),
    onSuccess: invalidate,
  });
}

export function useMarkNoShow() {
  const invalidate = useInvalidateBookings();
  return useMutation({
    mutationFn: ({ bookingId, reason }: { bookingId: string; reason: string }) =>
      unwrap(
        api.POST('/api/v1/bookings/{booking_id}/no-show', {
          params: { path: { booking_id: bookingId } },
          body: { reason },
        }),
      ),
    onSuccess: invalidate,
  });
}
