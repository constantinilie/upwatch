const numberFormat = new Intl.NumberFormat('ro-RO')

/** 12345 → "12.345" (Romanian thousands separator). */
export function formatNumber(value: number) {
  return numberFormat.format(value)
}
