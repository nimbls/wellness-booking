import {
  Alert,
  Anchor,
  Button,
  Collapse,
  Group,
  Loader,
  Modal,
  NumberInput,
  Paper,
  SegmentedControl,
  Stack,
  Text,
  TextInput,
  Textarea,
  UnstyledButton,
} from '@mantine/core';
import { useForm } from '@mantine/form';
import { useDebouncedValue } from '@mantine/hooks';
import { notifications } from '@mantine/notifications';
import { type ReactNode, useState } from 'react';

import { ApiError, type Schemas } from '../api/client';
import { useBookSlot, useClientSearch, useCreateClient } from '../api/queries';
import { formatAmount, toKopecks } from '../format';

export type ClientBrief = Pick<Schemas['ClientBriefOut'], 'id' | 'full_name' | 'phone'>;
type DiscountChoice = 'none' | Schemas['DiscountType'];

interface BookSlotModalProps {
  slotId: string;
  /** Цена услуги слота в копейках — сумма брони по умолчанию (ADR-0004). */
  servicePrice: number;
  started: boolean;
  /** Бронь по заявке: заявка переходит в `booked`. */
  inquiryId?: string;
  /** Клиент заявки; его можно заменить на другого (ADR-0035). */
  initialClient?: ClientBrief | null;
  /** Какое занятие выбрано — когда слот выбирают не из календаря. */
  summary?: ReactNode;
  onClose: () => void;
  /** После записи; по умолчанию — `onClose`. */
  onBooked?: () => void;
}

/** Запись на слот: клиент из найденных или новый, сумма и скидка (ADR-0033, ADR-0055). */
export function BookSlotModal({
  slotId,
  servicePrice,
  started,
  inquiryId,
  initialClient = null,
  summary,
  onClose,
  onBooked = onClose,
}: BookSlotModalProps) {
  const [client, setClient] = useState<ClientBrief | null>(initialClient);
  const [creating, setCreating] = useState(false);
  const [query, setQuery] = useState('');
  const [priceOpen, setPriceOpen] = useState(false);
  const [price, setPrice] = useState<number | string>(servicePrice / 100);
  const [discountType, setDiscountType] = useState<DiscountChoice>('none');
  const [discountValue, setDiscountValue] = useState<number | string>('');

  const createClient = useCreateClient();
  const bookSlot = useBookSlot();
  const newClient = useForm({
    initialValues: {
      full_name: '',
      phone: '',
      email: '',
      reason_for_visit: '',
      health_notes: '',
      internal_notes: '',
    },
    validate: {
      full_name: (value) => (value.trim() ? null : 'Укажите ФИО'),
      phone: (value) => (value.replace(/\D/g, '').length >= 11 ? null : 'Телефон с кодом страны'),
    },
  });

  const priceKopecks = typeof price === 'number' ? toKopecks(price) : servicePrice;
  const discount = discountType === 'none' || typeof discountValue !== 'number'
    ? null
    : {
        discount_type: discountType,
        discount_value: discountType === 'amount' ? toKopecks(discountValue) : discountValue,
      };
  const discountMissing = discountType !== 'none' && discount === null;

  function startNewClient() {
    // Набранное в поиске переносится в форму: цифры — в телефон, остальное — в ФИО.
    const typed = query.trim();
    newClient.setValues(/\d/.test(typed) ? { phone: typed } : { full_name: typed });
    setCreating(true);
  }

  async function submit() {
    let target = client;
    if (target === null) {
      if (newClient.validate().hasErrors) {
        return;
      }
      const values = newClient.getValues();
      try {
        target = await createClient.mutateAsync({
          full_name: values.full_name.trim(),
          phone: values.phone,
          email: values.email.trim() || null,
          reason_for_visit: values.reason_for_visit.trim() || null,
          health_notes: values.health_notes.trim() || null,
          internal_notes: values.internal_notes.trim() || null,
        });
      } catch (error) {
        // Телефон уже у клиента — показываем его в поиске, второго не заводим (ADR-0055).
        if (error instanceof ApiError && error.error === 'ClientPhoneTaken') {
          setCreating(false);
          setQuery(values.phone);
        }
        return;
      }
      // Клиент уже создан: если запись не пройдёт, повтор не заведёт его второй раз.
      setClient(target);
      setCreating(false);
    }
    bookSlot.mutate(
      {
        client_id: target.id,
        slot_id: slotId,
        inquiry_id: inquiryId ?? null,
        price_amount: priceOpen ? priceKopecks : null,
        discount_type: priceOpen ? (discount?.discount_type ?? null) : null,
        discount_value: priceOpen ? (discount?.discount_value ?? null) : null,
      },
      {
        onSuccess: () => {
          notifications.show({ color: 'green', message: `${target.full_name} записан(а)` });
          onBooked();
        },
      },
    );
  }

  const busy = createClient.isPending || bookSlot.isPending;

  return (
    <Modal opened onClose={onClose} title="Запись на занятие" size="lg">
      <Stack>
        {summary}
        {started && (
          <Alert color="yellow">Занятие уже началось или прошло — запись задним числом.</Alert>
        )}

        {client ? (
          <Paper withBorder p="sm">
            <Group justify="space-between" wrap="nowrap">
              <div>
                <Text fw={500}>{client.full_name}</Text>
                <Text size="sm" c="dimmed">
                  {client.phone}
                </Text>
              </div>
              <Button variant="subtle" size="xs" onClick={() => setClient(null)} disabled={busy}>
                Другой клиент
              </Button>
            </Group>
          </Paper>
        ) : creating ? (
          <Stack gap="xs">
            <Group justify="space-between">
              <Text fw={500}>Новый клиент</Text>
              <Anchor component="button" size="sm" onClick={() => setCreating(false)}>
                К поиску
              </Anchor>
            </Group>
            <TextInput label="ФИО" withAsterisk maxLength={200} {...newClient.getInputProps('full_name')} />
            <TextInput
              label="Телефон"
              withAsterisk
              type="tel"
              placeholder="+7 900 000-00-00"
              maxLength={32}
              {...newClient.getInputProps('phone')}
            />
            <TextInput label="Эл. почта" type="email" maxLength={254} {...newClient.getInputProps('email')} />
            <Textarea
              label="Причина обращения"
              autosize
              maxLength={4000}
              {...newClient.getInputProps('reason_for_visit')}
            />
            <Textarea
              label="Состояние здоровья, жалобы"
              autosize
              maxLength={4000}
              {...newClient.getInputProps('health_notes')}
            />
            <Textarea
              label="Служебные пометки"
              description="Клиенту не показываются"
              autosize
              maxLength={4000}
              {...newClient.getInputProps('internal_notes')}
            />
          </Stack>
        ) : (
          <ClientSearch query={query} onQuery={setQuery} onPick={setClient} onNew={startNewClient} />
        )}

        <div>
          <Anchor component="button" size="sm" onClick={() => setPriceOpen((open) => !open)}>
            {priceOpen ? 'Скрыть сумму и скидку' : 'Сумма и скидка'}
          </Anchor>
          <Collapse expanded={priceOpen}>
            <Stack gap="xs" mt="xs">
              <NumberInput
                label="Сумма, ₽"
                description={`Цена услуги: ${formatAmount(servicePrice)}`}
                min={0}
                decimalScale={2}
                thousandSeparator=" "
                value={price}
                onChange={setPrice}
              />
              <SegmentedControl
                value={discountType}
                onChange={(value) => {
                  setDiscountType(value as DiscountChoice);
                  setDiscountValue('');
                }}
                data={[
                  { value: 'none', label: 'Без скидки' },
                  { value: 'percent', label: 'Процент' },
                  { value: 'amount', label: 'Рубли' },
                ]}
              />
              {discountType !== 'none' && (
                <NumberInput
                  label={discountType === 'percent' ? 'Скидка, %' : 'Скидка, ₽'}
                  min={discountType === 'percent' ? 1 : 0.01}
                  max={discountType === 'percent' ? 100 : undefined}
                  decimalScale={discountType === 'percent' ? 0 : 2}
                  thousandSeparator=" "
                  value={discountValue}
                  onChange={setDiscountValue}
                />
              )}
              <Text size="sm">
                Итого: <b>{formatAmount(totalAmount(priceKopecks, discount))}</b>
              </Text>
            </Stack>
          </Collapse>
        </div>

        <Group justify="flex-end">
          <Button variant="default" onClick={onClose} disabled={busy}>
            Отмена
          </Button>
          <Button
            onClick={submit}
            loading={busy}
            disabled={(client === null && !creating) || (priceOpen && discountMissing)}
          >
            {client === null && creating ? 'Создать и записать' : 'Записать'}
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}

interface ClientSearchProps {
  query: string;
  onQuery: (query: string) => void;
  onPick: (client: ClientBrief) => void;
  onNew: () => void;
}

function ClientSearch({ query, onQuery, onPick, onNew }: ClientSearchProps) {
  const [debounced] = useDebouncedValue(query.trim(), 300);
  const { data: found, isFetching } = useClientSearch(debounced);
  const searched = debounced.length >= 2;

  return (
    <Stack gap="xs">
      <TextInput
        label="Клиент"
        placeholder="Телефон или часть ФИО"
        value={query}
        onChange={(event) => onQuery(event.currentTarget.value)}
        rightSection={isFetching ? <Loader size="xs" /> : null}
        maxLength={200}
        data-autofocus
      />
      {searched &&
        found?.map((client) => (
          <UnstyledButton key={client.id} onClick={() => onPick(client)}>
            <Paper withBorder p="xs">
              <Text fw={500}>{client.full_name}</Text>
              <Text size="sm" c="dimmed">
                {client.phone}
              </Text>
            </Paper>
          </UnstyledButton>
        ))}
      {searched && found?.length === 0 && !isFetching && (
        <Text size="sm" c="dimmed">
          Никого не нашли
        </Text>
      )}
      <Button variant="light" onClick={onNew}>
        Новый клиент
      </Button>
    </Stack>
  );
}

// Только для подсказки в форме; итог брони считает сервер (ADR-0012): процент
// округляется до копейки половиной вверх, итог не меньше нуля.
function totalAmount(
  price: number,
  discount: { discount_type: Schemas['DiscountType']; discount_value: number } | null,
): number {
  if (discount === null) {
    return price;
  }
  const off =
    discount.discount_type === 'percent'
      ? Math.round((price * discount.discount_value) / 100)
      : discount.discount_value;
  return Math.max(0, price - off);
}
