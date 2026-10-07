import { useSyncExternalStore } from 'react';

// Токен оператора (ADR-0046) вводится один раз и хранится в браузере (ADR-0049).
const KEY = 'bow.operatorToken';
const listeners = new Set<() => void>();

// Хранилище может быть недоступно (приватный режим, запрет сайта) — тогда токен живёт
// только в памяти вкладки.
let memoryToken: string | null = null;

export function getToken(): string | null {
  try {
    return localStorage.getItem(KEY) ?? memoryToken;
  } catch {
    return memoryToken;
  }
}

export function setToken(token: string): void {
  memoryToken = token;
  try {
    localStorage.setItem(KEY, token);
  } catch {
    // остаётся токен в памяти
  }
  notify();
}

export function clearToken(): void {
  memoryToken = null;
  try {
    localStorage.removeItem(KEY);
  } catch {
    // нечего удалять
  }
  notify();
}

export function useToken(): string | null {
  return useSyncExternalStore(subscribe, getToken);
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function notify(): void {
  listeners.forEach((listener) => listener());
}
