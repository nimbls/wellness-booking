import type { Schemas } from '../api/client';

type Catalog = Schemas['CatalogOut'];

export interface CatalogChoice {
  serviceId: string | null;
  roomId: string | null;
  specialistId: string | null;
}

export interface AllowedIds {
  services: Set<string>;
  rooms: Set<string>;
  specialists: Set<string>;
}

/** Что подходит к выбранному по связям справочника `SpecialistService` и `RoomSpecialist`
 * (ADR-0057). Каждый список сужается двумя другими; пустой выбор не сужает. Зал и услуга
 * связаны только через специалиста. */
export function allowedByCatalog(catalog: Catalog, choice: CatalogChoice): AllowedIds {
  const servicesOf = groupBySpecialist(
    catalog.specialist_services.map((link) => [link.specialist_id, link.service_id]),
  );
  const roomsOf = groupBySpecialist(
    catalog.room_specialists.map((link) => [link.specialist_id, link.room_id]),
  );
  const doesService = (specialistId: string, serviceId: string | null) =>
    serviceId === null || (servicesOf.get(specialistId)?.has(serviceId) ?? false);
  const worksIn = (specialistId: string, roomId: string | null) =>
    roomId === null || (roomsOf.get(specialistId)?.has(roomId) ?? false);
  const specialistIds = catalog.specialists.map((specialist) => specialist.id);
  const candidates = (fits: (specialistId: string) => boolean) =>
    choice.specialistId === null ? specialistIds.filter(fits) : [choice.specialistId];

  const services = new Set<string>();
  for (const specialistId of candidates((id) => worksIn(id, choice.roomId))) {
    servicesOf.get(specialistId)?.forEach((serviceId) => services.add(serviceId));
  }
  const rooms = new Set<string>();
  for (const specialistId of candidates((id) => doesService(id, choice.serviceId))) {
    roomsOf.get(specialistId)?.forEach((roomId) => rooms.add(roomId));
  }
  const specialists = new Set(
    specialistIds.filter((id) => doesService(id, choice.serviceId) && worksIn(id, choice.roomId)),
  );

  return { services, rooms, specialists };
}

function groupBySpecialist(links: [string, string][]): Map<string, Set<string>> {
  const grouped = new Map<string, Set<string>>();
  for (const [specialistId, id] of links) {
    grouped.set(specialistId, (grouped.get(specialistId) ?? new Set()).add(id));
  }
  return grouped;
}

/** Выбранное сочетание есть в справочнике — иначе слотов под него, скорее всего, нет. */
export function isAllowedChoice(allowed: AllowedIds, choice: CatalogChoice): boolean {
  return (
    (choice.serviceId === null || allowed.services.has(choice.serviceId)) &&
    (choice.roomId === null || allowed.rooms.has(choice.roomId)) &&
    (choice.specialistId === null || allowed.specialists.has(choice.specialistId))
  );
}
