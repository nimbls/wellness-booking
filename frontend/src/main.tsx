import '@mantine/core/styles.css';
import '@mantine/dates/styles.css';
import '@mantine/notifications/styles.css';

import { MantineProvider } from '@mantine/core';
import { DatesProvider } from '@mantine/dates';
import { Notifications, notifications } from '@mantine/notifications';
import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { createBrowserRouter, RouterProvider } from 'react-router';

import { ApiError } from './api/client';
import { JoinPage } from './auth/JoinPage';
import { LoginPage } from './auth/LoginPage';
import { RequireToken } from './auth/RequireToken';
import { CalendarPage } from './calendar/CalendarPage';
import { CallsPage } from './calls/CallsPage';
import { CatalogPage } from './catalog/CatalogPage';
import { ClientsPage } from './clients/ClientsPage';
import { InquiriesPage } from './inquiries/InquiriesPage';
import { AppLayout } from './layout/AppLayout';
import { SchedulePage } from './schedule/SchedulePage';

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
  { path: '/join', element: <JoinPage /> },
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
        element: <CalendarPage />,
      },
      { path: 'inquiries', element: <InquiriesPage /> },
      { path: 'clients', element: <ClientsPage /> },
      { path: 'schedule', element: <SchedulePage /> },
      { path: 'calls', element: <CallsPage /> },
      // Ключи — чтобы при переходе между экранами справочника не переносилась вкладка.
      {
        path: 'catalog',
        element: (
          <CatalogPage
            key="catalog"
            title="Специалисты и залы"
            sections={['specialists', 'rooms']}
          />
        ),
      },
      {
        path: 'services',
        element: <CatalogPage key="services" title="Услуги" sections={['services']} />,
      },
    ],
  },
], { basename: '/app' });

const root = document.getElementById('root');
if (!root) {
  throw new Error('Нет элемента #root');
}

createRoot(root).render(
  <StrictMode>
    <MantineProvider defaultColorScheme="auto">
      <DatesProvider settings={{ locale: 'ru', firstDayOfWeek: 1 }}>
        <Notifications />
        <QueryClientProvider client={queryClient}>
          <RouterProvider router={router} />
        </QueryClientProvider>
      </DatesProvider>
    </MantineProvider>
  </StrictMode>,
);
