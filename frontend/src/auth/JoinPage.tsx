import {
  Alert,
  Button,
  Center,
  Code,
  CopyButton,
  Paper,
  Stack,
  Text,
  TextInput,
  Title,
} from '@mantine/core';
import { useForm } from '@mantine/form';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';

import { api } from '../api/client';
import { setToken } from './token';

// Код приглашения — в адресе после `#` (ADR-0063): браузер не отправляет его серверу.
function readCode(): string {
  return decodeURIComponent(window.location.hash.slice(1));
}

interface Values {
  full_name: string;
  phone: string;
}

/** Регистрация оператора по ссылке-приглашению (ADR-0063): ФИО и телефон, затем вход. */
export function JoinPage() {
  const navigate = useNavigate();
  const [code] = useState(readCode);
  const [saving, setSaving] = useState(false);
  const [rejected, setRejected] = useState(false);
  const [issued, setIssued] = useState<string | null>(null);
  const form = useForm<Values>({
    initialValues: { full_name: '', phone: '' },
    validate: { full_name: (value) => (value.trim() ? null : 'Укажите ФИО') },
  });

  // Код убирается из адреса, чтобы не остаться в истории браузера.
  useEffect(() => {
    if (window.location.hash) {
      window.history.replaceState(null, '', window.location.pathname + window.location.search);
    }
  }, []);

  async function submit(values: Values) {
    setSaving(true);
    try {
      const { data, error, response } = await api.POST(
        '/api/v1/operator-invitations/acceptance',
        {
          body: {
            code,
            full_name: values.full_name.trim(),
            phone: values.phone.trim() || null,
          },
        },
      );
      if (data) {
        setToken(data.token);
        setIssued(data.token);
      } else if (response.status === 401) {
        setRejected(true);
      } else if (error && typeof error === 'object' && 'error' in error && error.error === 'InvalidPhone') {
        form.setFieldError('phone', 'Телефон с кодом страны, например +7 900 000-00-00');
      } else {
        form.setFieldError('full_name', `Ошибка сервера: ${response.status}`);
      }
    } catch {
      form.setFieldError('full_name', 'Сервер недоступен');
    } finally {
      setSaving(false);
    }
  }

  return (
    <Center mih="100dvh" p="md">
      <Paper withBorder p="lg" radius="md" w="100%" maw={440}>
        <Stack>
          <Title order={2}>Регистрация</Title>
          {!code || rejected ? (
            <Alert color="red" title="Ссылка не действует">
              Ссылка неполная, истекла или уже использована. Попросите руководителя выдать
              новую.
            </Alert>
          ) : issued ? (
            <>
              <Text size="sm">
                Готово, вы вошли. Ниже — ваш токен для входа на другом устройстве или после
                выхода. Он показывается один раз: сохраните его в менеджере паролей и никому
                не пересылайте.
              </Text>
              <Code block>{issued}</Code>
              <CopyButton value={issued}>
                {({ copied, copy }) => (
                  <Button variant="default" onClick={copy}>
                    {copied ? 'Скопировано' : 'Скопировать токен'}
                  </Button>
                )}
              </CopyButton>
              <Button onClick={() => navigate('/', { replace: true })}>Перейти в систему</Button>
            </>
          ) : (
            <form onSubmit={form.onSubmit(submit)}>
              <Stack>
                <Text size="sm" c="dimmed">
                  Укажите свои данные: под этим именем ваши действия будут видны в системе.
                  Ссылка действует один раз.
                </Text>
                <TextInput
                  label="ФИО"
                  withAsterisk
                  maxLength={200}
                  autoComplete="name"
                  {...form.getInputProps('full_name')}
                />
                <TextInput
                  label="Телефон"
                  placeholder="+7 900 000-00-00"
                  maxLength={32}
                  autoComplete="tel"
                  {...form.getInputProps('phone')}
                />
                <Button type="submit" loading={saving}>
                  Зарегистрироваться
                </Button>
              </Stack>
            </form>
          )}
        </Stack>
      </Paper>
    </Center>
  );
}
