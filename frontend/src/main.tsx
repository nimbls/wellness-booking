import '@mantine/core/styles.css';
import '@mantine/notifications/styles.css';

import { MantineProvider } from '@mantine/core';
import { Notifications, notifications } from '@mantine/notifications';
import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { createBrowserRouter, RouterProvider } from 'react-router';

import { ApiError } from './api/client';
import { LoginPage } from './auth/LoginPage';
import { RequireToken } from './auth/RequireToken';
import { AppLayout } from './layout/AppLayout';
import { CatalogPage } from './pages/CatalogPage';
import { Placeholder } from './pages/Placeholder';

function showError(error: Error) {
  // 401 уже вернул на экран входа (api/client.ts).
  if (error instanceof ApiError && error.status === 401) {
    return;
  }
  notifications.show({ color: 'red', title: 'Ошибка', message: error.message });
}

const queryClient = new QueryClient({
  queryCache: new QueryCache({ onError: showError }),
  mutationCache: new MutationCache({ onError: showError }),
  defaultOptions: {
    queries: {
      // Ошибки запроса (4xx) повтором не исправить, сбои сети и сервера — можно.
      retry: (count, error) =>
        count < 2 && !(error instanceof ApiError && error.status < 500),
    },
  },
});

const router = createBrowserRouter([
  { path: '/login', element: <LoginPage /> },
  {
    path: '/',
    element: (
      <RequireToken>
        <AppLayout />
      </RequireToken>
    ),
    children: [
      {
        index: true,
        element: (
          <Placeholder title="Календарь" next="Блок «Сейчас», месяц и список дня — следующая часть." />
        ),
      },
      {
        path: 'inquiries',
        element: <Placeholder title="Заявки" next="Разбор заявок — в следующих частях." />,
      },
      {
        path: 'clients',
        element: <Placeholder title="Клиенты" next="Поиск и карточка клиента — в следующих частях." />,
      },
      { path: 'catalog', element: <CatalogPage /> },
    ],
  },
]);

const root = document.getElementById('root');
if (!root) {
  throw new Error('Нет элемента #root');
}

createRoot(root).render(
  <StrictMode>
    <MantineProvider defaultColorScheme="auto">
      <Notifications />
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </MantineProvider>
  </StrictMode>,
);
