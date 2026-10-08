import { useEffect, useState } from 'react';

/** Текущий момент в миллисекундах, обновляется раз в 30 секунд: «идёт», «не отмечена»
 * и блок «Сейчас» меняются со временем без новых данных. */
export function useNow(): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer);
  }, []);
  return now;
}
