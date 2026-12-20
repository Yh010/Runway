export const money = (amount, currency = 'USD', compact = false) =>
  Number(amount).toLocaleString('en-US', {
    style: 'currency',
    currency,
    notation: compact ? 'compact' : 'standard',
    maximumFractionDigits: compact ? 1 : 2,
    minimumFractionDigits: compact ? 0 : 2,
  })
export const day = (iso) =>
  new Date(iso + 'T12:00').toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
  })
