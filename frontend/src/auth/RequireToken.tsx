import type { ReactNode } from 'react';
import { Navigate } from 'react-router';

import { useToken } from './token';

export function RequireToken({ children }: { children: ReactNode }) {
  const token = useToken();
  return token ? children : <Navigate to="/login" replace />;
}
