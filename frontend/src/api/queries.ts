import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api, ApiError, type Schemas, unwrap } from "./client";

export interface SlotFilters {
  roomId: string | null;
  specialistId: string | null;
}

export const queryKeys = {
  alerts: ["alerts"] as const,
  catalog: ["catalog"] as const,
  catalogWithDeleted: ["catalog", "with_deleted"] as const,
  slots: ["slots"] as const,
  slotList: (dateFrom: string, dateTo: string, filters: SlotFilters) =>
    [
      "slots",
      "list",
      dateFrom,
      dateTo,
      filters.roomId,
      filters.specialistId,
    ] as const,
  slot: (slotId: string) => ["slots", "one", slotId] as const,
  clientSearch: (query: string) => ["clients", "search", query] as const,
  clientList: ["clients", "list"] as const,
  client: (clientId: string) => ["clients", "one", clientId] as const,
  clientBookingList: ["clients", "bookings"] as const,
  clientBookings: (clientId: string) =>
    ["clients", "bookings", clientId] as const,
  scheduleRules: ["schedule", "rules"] as const,
  scheduleExceptions: ["schedule", "exceptions"] as const,
  me: ["me"] as const,
  calls: ["calls"] as const,
  inquiries: ["inquiries"] as const,
  inquiryList: (filters: InquiryFilters) =>
    [
      "inquiries",
      "list",
      filters.statuses.join(","),
      filters.dateFrom,
      filters.dateTo,
    ] as const,
};

/** Счётчики для значков навигации (ADR-0048); обновляются раз в минуту. */
export function useAlerts() {
  return useQuery({
    queryKey: queryKeys.alerts,
    queryFn: () => unwrap(api.GET("/api/v1/alerts")),
    refetchInterval: 60_000,
  });
}

/** Справочники меняются редко — без повторных запросов пять минут. */
export function useCatalog() {
  return useQuery({
    queryKey: queryKeys.catalog,
    queryFn: () => unwrap(api.GET("/api/v1/catalog")),
    staleTime: 5 * 60_000,
  });
}

/** Справочники с удалёнными записями — для подписей прошлых слотов (ADR-0053). */
export function useCatalogWithDeleted() {
  return useQuery({
    queryKey: queryKeys.catalogWithDeleted,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/catalog", {
          params: { query: { with_deleted: true } },
        }),
      ),
    staleTime: 5 * 60_000,
  });
}

/** После изменения справочника — оба варианта `GET /catalog` (общий префикс ключа). */
function useInvalidateCatalog() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: queryKeys.catalog });
}

/** `StillInUse` называет запись по id — в сообщении для оператора подставляется имя. */
async function withName<T>(
  request: Promise<T>,
  id: string,
  name: string,
): Promise<T> {
  try {
    return await request;
  } catch (error) {
    if (error instanceof ApiError && error.error === "StillInUse") {
      throw new ApiError(
        error.status,
        error.error,
        error.message.replace(id, `«${name}»`),
      );
    }
    throw error;
  }
}

interface Save<T> {
  /** `null` — новая запись. */
  id: string | null;
  body: T;
}

interface Removal {
  id: string;
  name: string;
}

export function useSaveRoom() {
  const invalidate = useInvalidateCatalog();
  return useMutation({
    mutationFn: ({ id, body }: Save<Schemas["RoomIn"]>) =>
      id === null
        ? unwrap(api.POST("/api/v1/rooms", { body }))
        : unwrap(
            api.PUT("/api/v1/rooms/{room_id}", {
              params: { path: { room_id: id } },
              body,
            }),
          ),
    onSuccess: invalidate,
  });
}

export function useDeleteRoom() {
  const invalidate = useInvalidateCatalog();
  return useMutation({
    mutationFn: ({ id, name }: Removal) =>
      withName(
        unwrap(
          api.DELETE("/api/v1/rooms/{room_id}", {
            params: { path: { room_id: id } },
          }),
        ),
        id,
        name,
      ),
    onSuccess: invalidate,
  });
}

export function useSaveSpecialist() {
  const invalidate = useInvalidateCatalog();
  return useMutation({
    mutationFn: ({ id, body }: Save<Schemas["SpecialistIn"]>) =>
      id === null
        ? unwrap(api.POST("/api/v1/specialists", { body }))
        : unwrap(
            api.PUT("/api/v1/specialists/{specialist_id}", {
              params: { path: { specialist_id: id } },
              body,
            }),
          ),
    onSuccess: invalidate,
  });
}

export function useDeleteSpecialist() {
  const invalidate = useInvalidateCatalog();
  return useMutation({
    mutationFn: ({ id, name }: Removal) =>
      withName(
        unwrap(
          api.DELETE("/api/v1/specialists/{specialist_id}", {
            params: { path: { specialist_id: id } },
          }),
        ),
        id,
        name,
      ),
    onSuccess: invalidate,
  });
}

export function useSaveService() {
  const invalidate = useInvalidateCatalog();
  return useMutation({
    mutationFn: ({ id, body }: Save<Schemas["ServiceIn"]>) =>
      id === null
        ? unwrap(api.POST("/api/v1/services", { body }))
        : unwrap(
            api.PUT("/api/v1/services/{service_id}", {
              params: { path: { service_id: id } },
              body,
            }),
          ),
    onSuccess: invalidate,
  });
}

export function useDeleteService() {
  const invalidate = useInvalidateCatalog();
  return useMutation({
    mutationFn: ({ id, name }: Removal) =>
      withName(
        unwrap(
          api.DELETE("/api/v1/services/{service_id}", {
            params: { path: { service_id: id } },
          }),
        ),
        id,
        name,
      ),
    onSuccess: invalidate,
  });
}

export interface SpecialistLinks {
  specialistId: string;
  addServices: string[];
  removeServices: string[];
  addRooms: string[];
  removeRooms: string[];
}

/** Ставит и снимает связи специалиста с услугами и залами (ADR-0031, ADR-0053). Каждая
 * связь — отдельный запрос: при частичной ошибке справочник перечитывается и показывает,
 * что успело сохраниться. */
export function useSetSpecialistLinks() {
  const invalidate = useInvalidateCatalog();
  return useMutation({
    mutationFn: ({
      specialistId,
      addServices,
      removeServices,
      addRooms,
      removeRooms,
    }: SpecialistLinks) => {
      const specialist = { specialist_id: specialistId };
      return Promise.all([
        ...addServices.map((serviceId) =>
          unwrap(
            api.PUT(
              "/api/v1/specialists/{specialist_id}/services/{service_id}",
              {
                params: { path: { ...specialist, service_id: serviceId } },
              },
            ),
          ),
        ),
        ...removeServices.map((serviceId) =>
          unwrap(
            api.DELETE(
              "/api/v1/specialists/{specialist_id}/services/{service_id}",
              {
                params: { path: { ...specialist, service_id: serviceId } },
              },
            ),
          ),
        ),
        ...addRooms.map((roomId) =>
          unwrap(
            api.PUT("/api/v1/rooms/{room_id}/specialists/{specialist_id}", {
              params: { path: { ...specialist, room_id: roomId } },
            }),
          ),
        ),
        ...removeRooms.map((roomId) =>
          unwrap(
            api.DELETE("/api/v1/rooms/{room_id}/specialists/{specialist_id}", {
              params: { path: { ...specialist, room_id: roomId } },
            }),
          ),
        ),
      ]);
    },
    onSettled: invalidate,
  });
}

/** Слоты с местными датами центра `dateFrom`–`dateTo` включительно, со счётчиками броней.
 * Брони меняют другие операторы — обновление раз в минуту. */
export function useSlots(
  dateFrom: string,
  dateTo: string,
  filters: SlotFilters,
) {
  return useQuery({
    queryKey: queryKeys.slotList(dateFrom, dateTo, filters),
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/slots", {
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
    queryKey: queryKeys.slot(slotId ?? ""),
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/slots/{slot_id}", {
          params: { path: { slot_id: slotId ?? "" } },
        }),
      ),
    enabled: slotId !== null,
    refetchInterval: 60_000,
  });
}

/** После отметки меняются брони слота и клиента, счётчики в календаре и значки
 * навигации. */
function useInvalidateBookings() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.slots }),
      queryClient.invalidateQueries({ queryKey: queryKeys.alerts }),
      queryClient.invalidateQueries({ queryKey: queryKeys.clientBookingList }),
    ]);
}

export function useMarkVisit() {
  const invalidate = useInvalidateBookings();
  return useMutation({
    mutationFn: (bookingId: string) =>
      unwrap(
        api.POST("/api/v1/bookings/{booking_id}/visit", {
          params: { path: { booking_id: bookingId } },
        }),
      ),
    onSuccess: invalidate,
  });
}

export function useMarkNoShow() {
  const invalidate = useInvalidateBookings();
  return useMutation({
    mutationFn: ({
      bookingId,
      reason,
    }: {
      bookingId: string;
      reason: string;
    }) =>
      unwrap(
        api.POST("/api/v1/bookings/{booking_id}/no-show", {
          params: { path: { booking_id: bookingId } },
          body: { reason },
        }),
      ),
    onSuccess: invalidate,
  });
}

/** Отмена слота необратима: его брони `active` переходят в `needs_attention` и
 * разбираются оператором (ADR-0007, ADR-0013). */
export function useCancelSlot() {
  const invalidate = useInvalidateBookings();
  return useMutation({
    mutationFn: (slotId: string) =>
      unwrap(
        api.POST("/api/v1/slots/{slot_id}/cancellation", {
          params: { path: { slot_id: slotId } },
        }),
      ),
    onSettled: invalidate,
  });
}

/** Клиенты по части телефона и частям ФИО (ADR-0055); запрос короче двух знаков не идёт. */
export function useClientSearch(query: string) {
  return useQuery({
    queryKey: queryKeys.clientSearch(query),
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/clients/search", { params: { query: { q: query } } }),
      ),
    enabled: query.length >= 2,
    placeholderData: (previous) => previous,
  });
}

/** Все клиенты по алфавиту ФИО, страницами по `CLIENT_PAGE` (ADR-0059). */
export const CLIENT_PAGE = 50;

export function useClientList() {
  return useInfiniteQuery({
    queryKey: queryKeys.clientList,
    queryFn: ({ pageParam }) =>
      unwrap(
        api.GET("/api/v1/clients/search", {
          params: { query: { offset: pageParam } },
        }),
      ),
    initialPageParam: 0,
    getNextPageParam: (last, pages) =>
      last.length === CLIENT_PAGE ? pages.length * CLIENT_PAGE : undefined,
  });
}

/** Телефон занят — 409, `ApiError` с `error === 'ClientPhoneTaken'` (ADR-0055). */
export function useCreateClient() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["ClientIn"]) =>
      unwrap(api.POST("/api/v1/clients", { body })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["clients"] }),
  });
}

/** Бронь по заявке переводит заявку в `booked` — список заявок тоже обновляется. После
 * ошибки — тоже: место мог занять, а заявку разобрать другой оператор. */
export function useBookSlot() {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateBookings();
  return useMutation({
    mutationFn: (body: Schemas["BookingIn"]) =>
      unwrap(api.POST("/api/v1/bookings", { body })),
    onSettled: () =>
      Promise.all([
        invalidate(),
        queryClient.invalidateQueries({ queryKey: queryKeys.inquiries }),
      ]),
  });
}

/** Клиент целиком: причина обращения и здоровье — для разбора заявки. */
export function useClient(clientId: string | null) {
  return useQuery({
    queryKey: queryKeys.client(clientId ?? ""),
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/clients/{client_id}", {
          params: { path: { client_id: clientId ?? "" } },
        }),
      ),
    enabled: clientId !== null,
  });
}

/** Статусы заявок и местные даты центра создания включительно; `null` — без границы
 * (ADR-0056). */
export interface InquiryFilters {
  statuses: Schemas["InquiryStatus"][];
  dateFrom: string | null;
  dateTo: string | null;
}

/** Брони клиента со слотами, сначала самые поздние. */
export function useClientBookings(clientId: string | null) {
  return useQuery({
    queryKey: queryKeys.clientBookings(clientId ?? ""),
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/clients/{client_id}/bookings", {
          params: { path: { client_id: clientId ?? "" } },
        }),
      ),
    enabled: clientId !== null,
  });
}

/** Обезличивание необратимо (ADR-0016). Имя меняется везде, где клиент показан: в поиске,
 * бронях слотов и заявках. */
export function useAnonymizeClient() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (clientId: string) =>
      unwrap(
        api.POST("/api/v1/clients/{client_id}/anonymization", {
          params: { path: { client_id: clientId } },
        }),
      ),
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: ["clients"] }),
        queryClient.invalidateQueries({ queryKey: queryKeys.slots }),
        queryClient.invalidateQueries({ queryKey: queryKeys.inquiries }),
      ]),
  });
}

/** Заявки по фильтрам, сначала самые старые (ADR-0048). Их разбирают несколько
 * операторов — обновление раз в минуту. */
export function useInquiries(filters: InquiryFilters) {
  return useQuery({
    queryKey: queryKeys.inquiryList(filters),
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/inquiries", {
          params: {
            query: {
              status: filters.statuses,
              date_from: filters.dateFrom ?? undefined,
              date_to: filters.dateTo ?? undefined,
            },
          },
        }),
      ),
    refetchInterval: 60_000,
  });
}

/** Заявка, принятая по телефону: автор — оператор токена (ADR-0058). Клиент ищется по
 * телефону, найденный не меняется (ADR-0036) — списки клиентов тоже обновляются. */
export function useCreateInquiry() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas['InquiryIn']) => unwrap(api.POST('/api/v1/inquiries', { body })),
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.inquiries }),
        queryClient.invalidateQueries({ queryKey: queryKeys.alerts }),
        queryClient.invalidateQueries({ queryKey: ['clients'] }),
      ]),
  });
}

/** Отказ по заявке: заявка уходит из списка, значок навигации уменьшается. Ошибка — тоже
 * повод обновить список: заявку мог уже разобрать другой оператор. */
export function useRejectInquiry() {
  const queryClient = useQueryClient();
  const invalidate = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.inquiries }),
      queryClient.invalidateQueries({ queryKey: queryKeys.alerts }),
    ]);
  return useMutation({
    mutationFn: ({
      inquiryId,
      reason,
    }: {
      inquiryId: string;
      reason: string;
    }) =>
      unwrap(
        api.POST("/api/v1/inquiries/{inquiry_id}/rejection", {
          params: { path: { inquiry_id: inquiryId } },
          body: { reason },
        }),
      ),
    onSettled: invalidate,
  });
}

/** Правила расписания, в том числе завершённые (ADR-0053). Меняются редко — без
 * регулярного обновления. */
export function useScheduleRules() {
  return useQuery({
    queryKey: queryKeys.scheduleRules,
    queryFn: () => unwrap(api.GET("/api/v1/schedule-rules")),
  });
}

export function useScheduleExceptions() {
  return useQuery({
    queryKey: queryKeys.scheduleExceptions,
    queryFn: () => unwrap(api.GET("/api/v1/schedule-exceptions")),
  });
}

/** Изменение расписания создаёт и удаляет слоты: вместе с правилами и исключениями —
 * календарь и значки навигации. */
function useInvalidateSchedule() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["schedule"] }),
      queryClient.invalidateQueries({ queryKey: queryKeys.slots }),
      queryClient.invalidateQueries({ queryKey: queryKeys.alerts }),
    ]);
}

export type ScheduleRuleFields = Omit<Schemas["ScheduleRuleIn"], "weekday" | "valid_from">;

export interface RulesCreation {
  /** Дни, на которые правило создано, и итог по каждому. */
  created: { weekday: number; change: Schemas["ScheduleRuleChangeOut"] }[];
  /** Дни, на которые сервер правило не принял, и причина. */
  failed: { weekday: number; message: string }[];
}

/** Правило в API — на один день недели. Несколько дней — по запросу на день, по
 * очереди; запросы не атомарны, итог говорит, какие дни не создались. */
export function useCreateScheduleRules() {
  const invalidate = useInvalidateSchedule();
  return useMutation({
    mutationFn: async ({
      weekdays,
      validFrom,
      fields,
    }: {
      weekdays: number[];
      validFrom: string;
      fields: ScheduleRuleFields;
    }): Promise<RulesCreation> => {
      const result: RulesCreation = { created: [], failed: [] };
      for (const weekday of weekdays) {
        try {
          const change = await unwrap(
            api.POST("/api/v1/schedule-rules", {
              body: { ...fields, weekday, valid_from: validFrom },
            }),
          );
          result.created.push({ weekday, change });
        } catch (error) {
          if (!(error instanceof ApiError)) {
            throw error;
          }
          result.failed.push({ weekday, message: error.message });
        }
      }
      return result;
    },
    onSettled: invalidate,
  });
}

/** Изменение правила с даты: старое завершается, новое действует с `date_from`
 * (ADR-0053). */
export function useReplaceScheduleRule() {
  const invalidate = useInvalidateSchedule();
  return useMutation({
    mutationFn: ({
      ruleId,
      body,
    }: {
      ruleId: string;
      body: Schemas["ScheduleRuleReplacementIn"];
    }) =>
      unwrap(
        api.POST("/api/v1/schedule-rules/{rule_id}/replacement", {
          params: { path: { rule_id: ruleId } },
          body,
        }),
      ),
    onSettled: invalidate,
  });
}

export function useEndScheduleRule() {
  const invalidate = useInvalidateSchedule();
  return useMutation({
    mutationFn: ({ ruleId, dateFrom }: { ruleId: string; dateFrom: string }) =>
      unwrap(
        api.POST("/api/v1/schedule-rules/{rule_id}/end", {
          params: { path: { rule_id: ruleId } },
          body: { date_from: dateFrom },
        }),
      ),
    onSettled: invalidate,
  });
}

/** Исключение не меняет созданные слоты: ответ называет задетые, отменяет их оператор
 * (ADR-0030, ADR-0053). */
export function useCreateScheduleException() {
  const invalidate = useInvalidateSchedule();
  return useMutation({
    mutationFn: (body: Schemas["ScheduleExceptionIn"]) =>
      unwrap(api.POST("/api/v1/schedule-exceptions", { body })),
    onSettled: invalidate,
  });
}

export function useDeleteScheduleException() {
  const invalidate = useInvalidateSchedule();
  return useMutation({
    mutationFn: (exceptionId: string) =>
      unwrap(
        api.DELETE("/api/v1/schedule-exceptions/{exception_id}", {
          params: { path: { exception_id: exceptionId } },
        }),
      ),
    onSettled: invalidate,
  });
}

/** Кто вошёл и его роль: функции владельца видны только ему (ADR-0064). */
export function useMe() {
  return useQuery({
    queryKey: queryKeys.me,
    queryFn: () => unwrap(api.GET("/api/v1/me")),
    staleTime: 5 * 60_000,
  });
}

/** Ссылки на видеозвонки владельца (ADR-0065); статус меняется при входе тренера и по
 * времени — обновление раз в 30 секунд. */
export function useCalls() {
  return useQuery({
    queryKey: queryKeys.calls,
    queryFn: () => unwrap(api.GET("/api/v1/calls")),
    refetchInterval: 30_000,
  });
}

export function useCreateCall() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (kind: Schemas["CallKind"]) =>
      unwrap(api.POST("/api/v1/calls", { body: { kind } })),
    onSettled: () => queryClient.invalidateQueries({ queryKey: queryKeys.calls }),
  });
}

export function useEndCall() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (callId: string) =>
      unwrap(
        api.POST("/api/v1/calls/{call_id}/end", {
          params: { path: { call_id: callId } },
        }),
      ),
    onSettled: () => queryClient.invalidateQueries({ queryKey: queryKeys.calls }),
  });
}
