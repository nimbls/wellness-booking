import { Button, Center, Paper, PasswordInput, Stack, Text, Title } from '@mantine/core';
import { useForm } from '@mantine/form';
import { useState } from 'react';
import { Navigate } from 'react-router';

import { api } from '../api/client';
import { setToken, useToken } from './token';

export function LoginPage() {
  const token = useToken();
  const [checking, setChecking] = useState(false);
  const form = useForm({
    initialValues: { token: '' },
    validate: { token: (value) => (value.trim() ? null : 'Введите токен') },
  });

  if (token) {
    return <Navigate to="/" replace />;
  }

  // Токен проверяется любым запросом: отдельного эндпоинта входа нет (ADR-0046).
  async function submit({ token }: { token: string }) {
    const value = token.trim();
    setChecking(true);
    try {
      const { response } = await api.GET('/api/v1/alerts', {
        headers: { Authorization: `Bearer ${value}` },
      });
      if (response.ok) {
        setToken(value);
      } else if (response.status === 401) {
        form.setFieldError('token', 'Токен не принят');
      } else {
        form.setFieldError('token', `Ошибка сервера: ${response.status}`);
      }
    } catch {
      form.setFieldError('token', 'Сервер недоступен');
    } finally {
      setChecking(false);
    }
  }

  return (
    <Center mih="100dvh" p="md">
      <Paper withBorder p="lg" radius="md" w="100%" maw={400}>
        <form onSubmit={form.onSubmit(submit)}>
          <Stack>
            <Title order={2}>База здоровья</Title>
            <Text size="sm" c="dimmed">
              Вход для оператора. Токен выдаёт администратор системы.
            </Text>
            <PasswordInput
              label="Токен оператора"
              autoComplete="current-password"
              {...form.getInputProps('token')}
            />
            <Button type="submit" loading={checking}>
              Войти
            </Button>
          </Stack>
        </form>
      </Paper>
    </Center>
  );
}
