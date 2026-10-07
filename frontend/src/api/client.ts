import createClient, { type Middleware } from 'openapi-fetch';

import { clearToken, getToken } from '../auth/token';
import type { components, paths } from './schema';

export type Schemas = components['schemas'];

/** Ошибка ответа API: `error` — имя ошибки модуля (`NotFound`, `CapacityExceeded`, …). */
export class ApiError extends Error {
  readonly status: number;
  readonly error: string;

  constructor(status: number, error: string, detail: string) {
    super(detail);
    this.status = status;
    this.error = error;
  }
}

const auth: Middleware = {
  onRequest({ request }) {
    const token = getToken();
    if (token && !request.headers.has('Authorization')) {
      request.headers.set('Authorization', `Bearer ${token}`);
    }
    return request;
  },
  onResponse({ request, response }) {
    // Токен отозван или изменён на сервере — обратно на вход. Проверка токена на экране
    // входа передаёт его заголовком сама и сохранённый не трогает.
    if (response.status === 401 && request.headers.get('Authorization') === `Bearer ${getToken()}`) {
      clearToken();
    }
    return response;
  },
};

export const api = createClient<paths>({ baseUrl: '' });
api.use(auth);

/** Данные ответа или `ApiError`: для `useQuery` и `useMutation`. */
export async function unwrap<T>(
  request: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await request;
  if (response.ok) {
    return data as T;
  }
  throw toApiError(response.status, error);
}

function toApiError(status: number, body: unknown): ApiError {
  if (body && typeof body === 'object' && 'error' in body && 'detail' in body) {
    return new ApiError(status, String(body.error), String(body.detail));
  }
  // Ошибка проверки запроса FastAPI: `detail` — список полей.
  if (body && typeof body === 'object' && 'detail' in body) {
    return new ApiError(status, 'ValidationError', JSON.stringify(body.detail));
  }
  return new ApiError(status, 'HttpError', `Ошибка сервера: ${status}`);
}
