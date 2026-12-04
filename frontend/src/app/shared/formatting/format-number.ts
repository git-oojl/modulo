export function formatNumber(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—';
  const number = Number(value);
  return Number.isFinite(number) ? new Intl.NumberFormat('es-MX', { maximumFractionDigits: 2 }).format(number) : '—';
}

export function formatMoney(value: string | number | null | undefined, currency = 'MXN'): string {
  if (value === null || value === undefined || value === '') return '—';
  const number = Number(value);
  if (!Number.isFinite(number)) return '—';
  return `$${new Intl.NumberFormat('es-MX', { minimumFractionDigits: Number.isInteger(number) ? 0 : 2, maximumFractionDigits: 2 }).format(number)} ${currency}`;
}
