import {
  Alert,
  Button,
  Group,
  Loader,
  Modal,
  Paper,
  Stack,
  Text,
  TextInput,
  Title,
  UnstyledButton,
} from "@mantine/core";
import { useDebouncedValue, useMediaQuery } from "@mantine/hooks";
import { notifications } from "@mantine/notifications";
import { IconSearch } from "@tabler/icons-react";
import { useState } from "react";
import { useSearchParams } from "react-router";

import { ApiError, type Schemas } from "../api/client";
import {
  useClientList,
  useClientSearch,
  useCreateClient,
} from "../api/queries";
import { MOBILE_QUERY } from "../layout/AppLayout";
import { ClientDrawer } from "./ClientDrawer";
import {
  NewClientFields,
  toClientIn,
  useNewClientForm,
  valuesFromSearch,
} from "./NewClientFields";

// Строка поиска и открытый клиент — в адресе: «назад» из карточки возвращает к найденным.
const PARAM = { query: "q", client: "client" } as const;

/** Клиенты: поиск по телефону или ФИО, без поиска — все по алфавиту, карточка, новый
 * клиент без заявки (ADR-0049, ADR-0055, ADR-0059). */
export function ClientsPage() {
  const isMobile = useMediaQuery(MOBILE_QUERY) ?? false;
  const [params, setParams] = useSearchParams();
  const query = params.get(PARAM.query) ?? "";
  const openId = params.get(PARAM.client);
  const [creating, setCreating] = useState(false);

  function setQuery(value: string) {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        if (value) {
          next.set(PARAM.query, value);
        } else {
          next.delete(PARAM.query);
        }
        return next;
      },
      { replace: true },
    );
  }

  function openClient(clientId: string) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      next.set(PARAM.client, clientId);
      return next;
    });
  }

  function close() {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        next.delete(PARAM.client);
        return next;
      },
      { replace: true },
    );
  }

  return (
    <Stack>
      <Group justify="space-between" align="baseline">
        <Title order={2}>Клиенты</Title>
        <Button variant="light" onClick={() => setCreating(true)}>
          Новый клиент
        </Button>
      </Group>
      <ClientResults query={query} onQuery={setQuery} onOpen={openClient} />
      {creating && (
        <NewClientModal
          query={query}
          onClose={() => setCreating(false)}
          onCreated={(clientId) => {
            setCreating(false);
            openClient(clientId);
          }}
          onPhoneTaken={(phone) => {
            setCreating(false);
            setQuery(phone);
          }}
        />
      )}
      <ClientDrawer clientId={openId} isMobile={isMobile} onClose={close} />
    </Stack>
  );
}

interface ClientResultsProps {
  query: string;
  onQuery: (query: string) => void;
  onOpen: (clientId: string) => void;
}

function ClientResults({ query, onQuery, onOpen }: ClientResultsProps) {
  const [debounced] = useDebouncedValue(query.trim(), 300);
  const { data: found, isFetching, error } = useClientSearch(debounced);
  const searched = debounced.length >= 2;

  return (
    <Stack gap="xs">
      <TextInput
        placeholder="Телефон или часть ФИО"
        aria-label="Поиск клиента"
        leftSection={<IconSearch size={16} />}
        rightSection={isFetching ? <Loader size="xs" /> : null}
        value={query}
        onChange={(event) => onQuery(event.currentTarget.value)}
        maxLength={200}
        autoFocus
      />
      {!searched && <AllClients onOpen={onOpen} />}
      {searched && error && <Alert color="red">{error.message}</Alert>}
      {searched &&
        found?.map((client) => (
          <ClientRow key={client.id} client={client} onOpen={onOpen} />
        ))}
      {searched && found?.length === 0 && !isFetching && (
        <Text size="sm" c="dimmed">
          Никого не нашли
        </Text>
      )}
      {/* Поиск отдаёт до 20 клиентов (ADR-0055). */}
      {searched && found?.length === 20 && (
        <Text size="xs" c="dimmed">
          Показаны первые 20 — уточните запрос.
        </Text>
      )}
    </Stack>
  );
}

/** Пока поиск не начат — все клиенты по алфавиту ФИО, по `CLIENT_PAGE` (ADR-0059). */
function AllClients({ onOpen }: { onOpen: (clientId: string) => void }) {
  const {
    data,
    error,
    isPending,
    hasNextPage,
    fetchNextPage,
    isFetchingNextPage,
  } = useClientList();
  const clients = data?.pages.flat() ?? [];

  if (error) {
    return <Alert color="red">{error.message}</Alert>;
  }
  if (isPending) {
    return <Loader size="sm" />;
  }
  return (
    <>
      {clients.map((client) => (
        <ClientRow key={client.id} client={client} onOpen={onOpen} />
      ))}
      {clients.length === 0 && (
        <Text size="sm" c="dimmed">
          Клиентов пока нет
        </Text>
      )}
      {hasNextPage && (
        <Button
          variant="subtle"
          onClick={() => fetchNextPage()}
          loading={isFetchingNextPage}
        >
          Показать ещё
        </Button>
      )}
    </>
  );
}

interface ClientRowProps {
  client: Schemas["ClientBriefOut"];
  onOpen: (clientId: string) => void;
}

function ClientRow({ client, onOpen }: ClientRowProps) {
  return (
    <UnstyledButton onClick={() => onOpen(client.id)} w="100%">
      <Paper withBorder p="sm">
        <Text fw={600} truncate>
          {client.full_name}
        </Text>
        <Text size="sm" c="dimmed">
          {client.phone}
        </Text>
      </Paper>
    </UnstyledButton>
  );
}

interface NewClientModalProps {
  /** Набранное в поиске — переносится в форму. */
  query: string;
  onClose: () => void;
  onCreated: (clientId: string) => void;
  /** Телефон уже у клиента — его ищут, второго не заводят (ADR-0055). */
  onPhoneTaken: (phone: string) => void;
}

function NewClientModal({
  query,
  onClose,
  onCreated,
  onPhoneTaken,
}: NewClientModalProps) {
  const createClient = useCreateClient();
  const newClient = useNewClientForm(valuesFromSearch(query));

  function submit() {
    if (newClient.validate().hasErrors) {
      return;
    }
    const values = newClient.getValues();
    createClient.mutate(toClientIn(values), {
      onSuccess: (client) => {
        notifications.show({
          color: "green",
          message: `${client.full_name}: клиент заведён`,
        });
        onCreated(client.id);
      },
      onError: (error) => {
        if (error instanceof ApiError && error.error === "ClientPhoneTaken") {
          onPhoneTaken(values.phone);
        }
      },
    });
  }

  return (
    <Modal opened onClose={onClose} title="Новый клиент" size="lg">
      <Stack>
        <NewClientFields form={newClient} />
        <Group justify="flex-end">
          <Button
            variant="default"
            onClick={onClose}
            disabled={createClient.isPending}
          >
            Отмена
          </Button>
          <Button onClick={submit} loading={createClient.isPending}>
            Создать
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
