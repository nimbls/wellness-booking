import { Alert, Badge, Group, Loader, Paper, Stack, Text, Title, UnstyledButton } from '@mantine/core';
import { useMediaQuery } from '@mantine/hooks';
import dayjs from 'dayjs';
import { useSearchParams } from 'react-router';

import type { Schemas } from '../api/client';
import { useInquiries } from '../api/queries';
import { MOBILE_QUERY } from '../layout/AppLayout';
import { InquiryDrawer } from './InquiryDrawer';
import { INQUIRY_STATUS, useInquiryWishes } from './labels';

// Открытая заявка — в адресе, как слот в календаре: «назад» её закрывает.
const PARAM_INQUIRY = 'inquiry';

/** Разбор заявок: `new` и `overdue`, сначала самые старые; бронь или отказ (ADR-0049). */
export function InquiriesPage() {
  const isMobile = useMediaQuery(MOBILE_QUERY) ?? false;
  const [params, setParams] = useSearchParams();
  const { data: inquiries, isPending, error } = useInquiries();
  const openId = params.get(PARAM_INQUIRY);
  // Разобранная заявка пропадает из списка — карточка закрывается вместе с ней.
  const open = inquiries?.find((inquiry) => inquiry.id === openId) ?? null;

  function openInquiry(inquiryId: string) {
    setParams({ [PARAM_INQUIRY]: inquiryId });
  }

  function close() {
    setParams({}, { replace: true });
  }

  const overdue = inquiries?.filter((inquiry) => inquiry.status === 'overdue').length ?? 0;

  return (
    <Stack>
      <Group justify="space-between" align="baseline">
        <Title order={2}>Заявки</Title>
        {overdue > 0 && (
          <Text c="red" size="sm">
            Просрочено: {overdue}
          </Text>
        )}
      </Group>
      {isPending && <Loader />}
      {error && <Alert color="red">{error.message}</Alert>}
      {inquiries?.length === 0 && <Text c="dimmed">Необработанных заявок нет</Text>}
      {inquiries?.map((inquiry) => (
        <InquiryRow key={inquiry.id} inquiry={inquiry} onOpen={openInquiry} />
      ))}
      <InquiryDrawer inquiry={open} isMobile={isMobile} onClose={close} />
    </Stack>
  );
}

interface InquiryRowProps {
  inquiry: Schemas['InquiryEntryOut'];
  onOpen: (inquiryId: string) => void;
}

/** Заявка в списке: клиент, когда оставлена, пожелания и комментарий. */
function InquiryRow({ inquiry, onOpen }: InquiryRowProps) {
  const wishes = useInquiryWishes()(inquiry);
  const status = INQUIRY_STATUS[inquiry.status];
  const client = inquiry.client;

  return (
    <UnstyledButton onClick={() => onOpen(inquiry.id)} w="100%">
      <Paper
        withBorder
        p="sm"
        style={{ borderLeft: `4px solid var(--mantine-color-${status.color}-filled)` }}
      >
        <Group justify="space-between" wrap="nowrap" align="flex-start">
          <div style={{ minWidth: 0 }}>
            <Text fw={600} truncate>
              {client?.full_name ?? 'Клиент удалён'}
            </Text>
            {client && (
              <Text size="sm" c="dimmed">
                {client.phone}
              </Text>
            )}
          </div>
          <Stack gap={4} align="flex-end">
            <Badge color={status.color} variant="light">
              {status.label}
            </Badge>
            <Text size="xs" c="dimmed" style={{ whiteSpace: 'nowrap' }}>
              {dayjs(inquiry.created_at).format('D MMM, HH:mm')}
            </Text>
          </Stack>
        </Group>
        {wishes.length > 0 && (
          <Text size="sm" mt={4}>
            {wishes.map((wish) => wish.value).join(' · ')}
          </Text>
        )}
        {inquiry.comment && (
          <Text size="sm" c="dimmed" mt={4} lineClamp={2}>
            {inquiry.comment}
          </Text>
        )}
      </Paper>
    </UnstyledButton>
  );
}
