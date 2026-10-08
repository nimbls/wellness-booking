import {
  Alert,
  Badge,
  Button,
  Chip,
  Group,
  Modal,
  NumberInput,
  Select,
  Stack,
  Text,
} from '@mantine/core';
import { DatePickerInput, TimeInput } from '@mantine/dates';
import { useForm } from '@mantine/form';
import { notifications } from '@mantine/notifications';
import dayjs from 'dayjs';
import { type ReactNode, useState } from 'react';

import type { Schemas } from '../api/client';
import {
  useCreateScheduleRules,
  useEndScheduleRule,
  useReplaceScheduleRule,
} from '../api/queries';
import { dayKey, WEEKDAY_NAMES } from '../calendar/dates';
import { byName } from '../catalog/sort';
import { formatDate, formatPeriod, formatTime, ruleState, WEEKDAY_TITLES } from './labels';
import type { Review } from './ReviewPanel';

const MAX_CAPACITY = 1000;

interface RuleModalProps {
  /** `null` — новое правило. */
  rule: Schemas['ScheduleRuleOut'] | null;
  /** Без удалённых: в правило ставятся только действующие записи справочника. */
  catalog: Schemas['CatalogOut'];
  /** Названия для показа правила — вместе с удалёнными. */
  labels: RuleLabels;
  /** Изменение завершено; `review` — слоты, которые оператор разбирает сам. */
  onDone: (review: Review | null) => void;
  onClose: () => void;
}

export interface RuleLabels {
  service: (id: string) => string;
  specialist: (id: string) => string;
  room: (id: string) => string;
}

/** Правило не редактируется на месте: «Изменить с даты» завершает старое и заводит новое,
 * «Завершить с даты» — только завершает (ADR-0053). */
export function RuleModal({ rule, catalog, labels, onDone, onClose }: RuleModalProps) {
  const [step, setStep] = useState<'view' | 'replace' | 'end'>('view');

  if (rule === null) {
    return (
      <Modal opened onClose={onClose} title="Новое правило" size="lg">
        <NewRule catalog={catalog} onDone={onDone} onCancel={onClose} />
      </Modal>
    );
  }

  return (
    <Modal
      opened
      onClose={onClose}
      size="lg"
      title={step === 'replace' ? 'Изменить правило с даты' : step === 'end' ? 'Завершить правило' : 'Правило'}
    >
      {step === 'view' && (
        <RuleView rule={rule} labels={labels} onReplace={() => setStep('replace')} onEnd={() => setStep('end')} />
      )}
      {step === 'replace' && (
        <ReplaceRule rule={rule} catalog={catalog} onDone={onDone} onCancel={() => setStep('view')} />
      )}
      {step === 'end' && <EndRule rule={rule} onDone={onDone} onCancel={() => setStep('view')} />}
    </Modal>
  );
}

function RuleView({
  rule,
  labels,
  onReplace,
  onEnd,
}: {
  rule: Schemas['ScheduleRuleOut'];
  labels: RuleLabels;
  onReplace: () => void;
  onEnd: () => void;
}) {
  const state = ruleState(rule, dayKey(dayjs()));
  return (
    <Stack>
      <div>
        <Text fw={600}>
          {WEEKDAY_TITLES[rule.weekday]}, {formatTime(rule.start_time)}–{formatTime(rule.end_time)}
        </Text>
        <Text>{labels.service(rule.service_id)}</Text>
        <Text size="sm" c="dimmed">
          {labels.specialist(rule.specialist_id)} · {labels.room(rule.room_id)} · мест{' '}
          {rule.capacity}
        </Text>
      </div>
      <Group gap="xs">
        <Badge color="gray" variant="outline" tt="none">
          {formatPeriod(rule.valid_from, rule.valid_until)}
        </Badge>
        {state === 'ended' && <Badge color="gray">Завершено</Badge>}
        {state === 'future' && <Badge variant="light">Ещё не действует</Badge>}
      </Group>
      {state === 'ended' ? (
        <Text size="sm" c="dimmed">
          Завершённое правило не меняется. Нужно снова — заведите новое.
        </Text>
      ) : (
        <Group justify="space-between">
          <Button variant="subtle" color="red" onClick={onEnd}>
            Завершить с даты…
          </Button>
          <Button onClick={onReplace}>Изменить с даты…</Button>
        </Group>
      )}
    </Stack>
  );
}

interface RuleValues {
  specialist_id: string | null;
  service_id: string | null;
  room_id: string | null;
  weekdays: string[];
  start_time: string;
  end_time: string;
  capacity: number | string;
  /** Новое правило — `valid_from`, изменение — `date_from`. */
  date: string | null;
  valid_until: string | null;
}

function useRuleForm(initial: RuleValues, multipleDays: boolean) {
  return useForm<RuleValues>({
    initialValues: initial,
    validate: {
      specialist_id: (value) => (value ? null : 'Выберите специалиста'),
      service_id: (value) => (value ? null : 'Выберите услугу'),
      room_id: (value) => (value ? null : 'Выберите зал'),
      weekdays: (value) =>
        value.length === 0
          ? 'Выберите день недели'
          : !multipleDays && value.length > 1
            ? 'Один день недели'
            : null,
      start_time: (value) => (value ? null : 'Укажите начало'),
      end_time: (value, values) =>
        !value ? 'Укажите окончание' : value <= values.start_time ? 'Позже начала' : null,
      capacity: (value) =>
        typeof value === 'number' && Number.isInteger(value) && value >= 1 && value <= MAX_CAPACITY
          ? null
          : `От 1 до ${MAX_CAPACITY}`,
      date: (value) => (value ? null : 'Укажите дату'),
      valid_until: (value, values) =>
        value && values.date && value < values.date ? 'Не раньше даты начала' : null,
    },
  });
}

/** Поля для API: время — `HH:MM`, местное время центра (ADR-0029). */
function ruleFields(values: RuleValues) {
  return {
    specialist_id: values.specialist_id ?? '',
    service_id: values.service_id ?? '',
    room_id: values.room_id ?? '',
    start_time: values.start_time,
    end_time: values.end_time,
    capacity: Number(values.capacity),
    valid_until: values.valid_until,
  };
}

function NewRule({
  catalog,
  onDone,
  onCancel,
}: {
  catalog: Schemas['CatalogOut'];
  onDone: (review: Review | null) => void;
  onCancel: () => void;
}) {
  const today = dayKey(dayjs());
  const create = useCreateScheduleRules();
  const [failed, setFailed] = useState<{ weekday: number; message: string }[]>([]);
  const form = useRuleForm(
    {
      specialist_id: null,
      service_id: null,
      room_id: null,
      weekdays: [],
      start_time: '',
      end_time: '',
      capacity: 1,
      date: today,
      valid_until: null,
    },
    true,
  );

  function submit() {
    if (form.validate().hasErrors) {
      return;
    }
    const values = form.getValues();
    create.mutate(
      {
        weekdays: values.weekdays.map(Number).sort(),
        validFrom: values.date ?? today,
        fields: ruleFields(values),
      },
      {
        onSuccess: ({ created, failed: notCreated }) => {
          if (created.length > 0) {
            const slots = created.reduce((sum, item) => sum + item.change.created_slots.length, 0);
            notifications.show({
              color: 'green',
              message: `Правил создано: ${created.length} (${created
                .map((item) => WEEKDAY_NAMES[item.weekday])
                .join(', ')}), слотов: ${slots}`,
            });
          }
          if (notCreated.length === 0) {
            onDone(null);
            return;
          }
          // Созданные дни снимаются: повтор отправит только несозданные.
          setFailed(
            notCreated.map((item) => ({ ...item, message: withNames(item.message, catalog) })),
          );
          form.setFieldValue(
            'weekdays',
            notCreated.map((item) => String(item.weekday)),
          );
        },
      },
    );
  }

  return (
    <RuleForm
      form={form}
      catalog={catalog}
      multipleDays
      dateLabel="Действует с"
      minDate={undefined}
      submitLabel="Создать"
      loading={create.isPending}
      onSubmit={submit}
      onCancel={onCancel}
      notice={
        failed.length > 0 && (
          <Alert color="red" title="Не все дни созданы">
            {failed.map((item) => (
              <Text key={item.weekday} size="sm">
                {WEEKDAY_TITLES[item.weekday]}: {item.message}
              </Text>
            ))}
          </Alert>
        )
      }
    />
  );
}

function ReplaceRule({
  rule,
  catalog,
  onDone,
  onCancel,
}: {
  rule: Schemas['ScheduleRuleOut'];
  catalog: Schemas['CatalogOut'];
  onDone: (review: Review | null) => void;
  onCancel: () => void;
}) {
  const today = dayKey(dayjs());
  const replace = useReplaceScheduleRule();
  const form = useRuleForm(
    {
      specialist_id: rule.specialist_id,
      service_id: rule.service_id,
      room_id: rule.room_id,
      weekdays: [String(rule.weekday)],
      start_time: formatTime(rule.start_time),
      end_time: formatTime(rule.end_time),
      capacity: rule.capacity,
      date: rule.valid_from > today ? rule.valid_from : today,
      valid_until: rule.valid_until,
    },
    false,
  );

  function submit() {
    if (form.validate().hasErrors) {
      return;
    }
    const values = form.getValues();
    const dateFrom = values.date ?? today;
    replace.mutate(
      {
        ruleId: rule.id,
        body: { ...ruleFields(values), weekday: Number(values.weekdays[0]), date_from: dateFrom },
      },
      {
        onSuccess: (change) => {
          notifications.show({
            color: 'green',
            message: `Правило изменено с ${formatDate(dateFrom)}. ${changeSummary(change)}`,
          });
          onDone(keptReview(change, 'Остались слоты прежнего правила с записями'));
        },
      },
    );
  }

  return (
    <RuleForm
      form={form}
      catalog={catalog}
      multipleDays={false}
      dateLabel="Изменить с"
      minDate={today}
      submitLabel="Изменить"
      loading={replace.isPending}
      onSubmit={submit}
      onCancel={onCancel}
      notice={
        <Text size="sm" c="dimmed">
          Прежнее правило будет действовать по день до этой даты. Его будущие слоты без
          записей удалятся, слоты с записями останутся — их покажем для разбора.
        </Text>
      }
    />
  );
}

function EndRule({
  rule,
  onDone,
  onCancel,
}: {
  rule: Schemas['ScheduleRuleOut'];
  onDone: (review: Review | null) => void;
  onCancel: () => void;
}) {
  const today = dayKey(dayjs());
  const end = useEndScheduleRule();
  const [dateFrom, setDateFrom] = useState<string | null>(
    rule.valid_from > today ? rule.valid_from : today,
  );
  const whole = dateFrom !== null && dateFrom <= rule.valid_from;

  function submit() {
    if (dateFrom === null) {
      return;
    }
    end.mutate(
      { ruleId: rule.id, dateFrom },
      {
        onSuccess: (change) => {
          notifications.show({
            color: 'gray',
            message: `${whole ? 'Правило удалено' : `Правило завершено с ${formatDate(dateFrom)}`}. ${changeSummary(change)}`,
          });
          onDone(keptReview(change, 'Остались слоты завершённого правила с записями'));
        },
      },
    );
  }

  return (
    <Stack>
      <DatePickerInput
        label="Не действует с"
        valueFormat="D MMMM YYYY"
        value={dateFrom}
        onChange={setDateFrom}
        minDate={today}
        maxDate={rule.valid_until ?? undefined}
        data-autofocus
      />
      <Text size="sm">
        {whole
          ? 'Правило ещё не начало действовать — оно удалится целиком.'
          : 'Правило будет действовать по день до этой даты.'}{' '}
        Будущие слоты без записей удалятся, слоты с записями останутся — их покажем для
        разбора.
      </Text>
      <Text size="sm" c="red">
        Вернуть правило нельзя — только завести новое.
      </Text>
      <Group justify="flex-end">
        <Button variant="default" onClick={onCancel} disabled={end.isPending}>
          Назад
        </Button>
        <Button color="red" onClick={submit} loading={end.isPending} disabled={dateFrom === null}>
          {whole ? 'Удалить правило' : 'Завершить'}
        </Button>
      </Group>
    </Stack>
  );
}

/** Ошибки связей называют записи справочника по id (`AssignmentNotAllowed`) — для
 * оператора подставляются названия. */
function withNames(message: string, catalog: Schemas['CatalogOut']): string {
  const names = [
    ...catalog.specialists.map((s) => [s.id, s.full_name] as const),
    ...catalog.services.map((s) => [s.id, s.name] as const),
    ...catalog.rooms.map((r) => [r.id, r.name] as const),
  ];
  return names.reduce((text, [id, name]) => text.replaceAll(id, `«${name}»`), message);
}

function changeSummary(change: Schemas['ScheduleRuleChangeOut']): string {
  return [
    `Слотов удалено: ${change.deleted_slots.length}`,
    change.created_slots.length > 0 && `создано: ${change.created_slots.length}`,
    change.kept_slots.length > 0 && `с записями осталось: ${change.kept_slots.length}`,
  ]
    .filter(Boolean)
    .join(', ');
}

function keptReview(change: Schemas['ScheduleRuleChangeOut'], title: string): Review | null {
  if (change.kept_slots.length === 0) {
    return null;
  }
  return {
    title,
    note:
      'На эти слоты есть записи, поэтому они не удалены. Если занятие не состоится — откройте слот, отмените его и предупредите клиентов.',
    slots: change.kept_slots,
  };
}

interface RuleFormProps {
  form: ReturnType<typeof useRuleForm>;
  catalog: Schemas['CatalogOut'];
  multipleDays: boolean;
  dateLabel: string;
  minDate: string | undefined;
  submitLabel: string;
  loading: boolean;
  onSubmit: () => void;
  onCancel: () => void;
  notice: ReactNode;
}

/** Услуги и залы — только связанные со специалистом: иначе правило не пройдёт проверку
 * связей (ADR-0031). */
function RuleForm({
  form,
  catalog,
  multipleDays,
  dateLabel,
  minDate,
  submitLabel,
  loading,
  onSubmit,
  onCancel,
  notice,
}: RuleFormProps) {
  const specialistId = form.getValues().specialist_id;
  const linkedServices = new Set(
    catalog.specialist_services
      .filter((link) => link.specialist_id === specialistId)
      .map((link) => link.service_id),
  );
  const linkedRooms = new Set(
    catalog.room_specialists
      .filter((link) => link.specialist_id === specialistId)
      .map((link) => link.room_id),
  );
  const specialists = [...catalog.specialists]
    .sort(byName((s) => s.full_name))
    .map((s) => ({ value: s.id, label: s.full_name }));
  const services = [...catalog.services]
    .filter((s) => specialistId === null || linkedServices.has(s.id))
    .sort(byName((s) => s.name))
    .map((s) => ({ value: s.id, label: s.name }));
  const rooms = [...catalog.rooms]
    .filter((r) => specialistId === null || linkedRooms.has(r.id))
    .sort(byName((r) => r.name))
    .map((r) => ({ value: r.id, label: r.name }));

  form.watch('specialist_id', ({ value }) => {
    const values = form.getValues();
    const services = new Set(
      catalog.specialist_services.filter((l) => l.specialist_id === value).map((l) => l.service_id),
    );
    const rooms = new Set(
      catalog.room_specialists.filter((l) => l.specialist_id === value).map((l) => l.room_id),
    );
    if (values.service_id && !services.has(values.service_id)) {
      form.setFieldValue('service_id', null);
    }
    if (values.room_id && !rooms.has(values.room_id)) {
      form.setFieldValue('room_id', null);
    }
  });

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
    >
      <Stack>
        {notice}
        <Select
          label="Специалист"
          withAsterisk
          searchable
          data={specialists}
          key={form.key('specialist_id')}
          {...form.getInputProps('specialist_id')}
        />
        <Group grow align="flex-start">
          <Select
            label="Услуга"
            withAsterisk
            data={services}
            nothingFoundMessage="Специалист не оказывает услуг"
            key={form.key('service_id')}
            {...form.getInputProps('service_id')}
          />
          <Select
            label="Зал"
            withAsterisk
            data={rooms}
            nothingFoundMessage="Специалист не работает в залах"
            key={form.key('room_id')}
            {...form.getInputProps('room_id')}
          />
        </Group>
        {specialistId !== null && (services.length === 0 || rooms.length === 0) && (
          <Text size="sm" c="orange">
            У специалиста нет {services.length === 0 ? 'услуг' : 'залов'} — добавьте их в
            разделе «Специалисты и залы».
          </Text>
        )}
        <Stack gap={4}>
          <Text size="sm" fw={500}>
            {multipleDays ? 'Дни недели' : 'День недели'}
          </Text>
          <Chip.Group
            multiple
            value={form.getValues().weekdays}
            onChange={(value) =>
              form.setFieldValue('weekdays', multipleDays ? value : value.slice(-1))
            }
          >
            <Group gap={6}>
              {WEEKDAY_NAMES.map((name, index) => (
                <Chip key={name} value={String(index)} size="sm">
                  {name}
                </Chip>
              ))}
            </Group>
          </Chip.Group>
          {form.errors.weekdays && (
            <Text size="xs" c="red">
              {form.errors.weekdays}
            </Text>
          )}
        </Stack>
        <Group grow align="flex-start">
          <TimeInput
            label="Начало"
            withAsterisk
            key={form.key('start_time')}
            {...form.getInputProps('start_time')}
          />
          <TimeInput
            label="Окончание"
            withAsterisk
            key={form.key('end_time')}
            {...form.getInputProps('end_time')}
          />
          <NumberInput
            label="Мест"
            withAsterisk
            min={1}
            max={MAX_CAPACITY}
            allowDecimal={false}
            key={form.key('capacity')}
            {...form.getInputProps('capacity')}
          />
        </Group>
        <Group grow align="flex-start">
          <DatePickerInput
            label={dateLabel}
            withAsterisk
            valueFormat="D MMMM YYYY"
            minDate={minDate}
            key={form.key('date')}
            {...form.getInputProps('date')}
          />
          <DatePickerInput
            label="Действует по"
            placeholder="Без срока"
            valueFormat="D MMMM YYYY"
            clearable
            key={form.key('valid_until')}
            {...form.getInputProps('valid_until')}
          />
        </Group>
        <Text size="xs" c="dimmed">
          Время — местное время центра. Слоты появятся сразу до горизонта генерации, дальше
          их создаёт ночная генерация.
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={onCancel} disabled={loading}>
            Отмена
          </Button>
          <Button type="submit" loading={loading}>
            {submitLabel}
          </Button>
        </Group>
      </Stack>
    </form>
  );
}
