// Суммы в API — целые копейки, валюта одна — рубль (ADR-0004).
const rubles = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB' });

export function formatAmount(amount: number): string {
  return rubles.format(amount / 100);
}
