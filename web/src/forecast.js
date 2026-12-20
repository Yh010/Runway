export function firstBreachWeek(rows) {
  const breaches = rows.filter((row) => row.shortfall > 0)
  return breaches.length
    ? Math.min(...breaches.map((row) => row.week))
    : Math.max(...rows.map((row) => row.week))
}

// The solver and forecast can return rows in different orders.
export function groupBySubsidiary(forecast, fundedRows) {
  const key = (row) => row.subsidiary + ':' + row.week
  const funded = new Map(fundedRows.map((row) => [key(row), row]))
  const groups = new Map()
  for (const row of forecast) {
    const name = row.subsidiary
    if (!groups.has(name)) groups.set(name, [])
    const adjustment = funded.get(key(row))
    const balance = adjustment
      ? { ...row, closing: adjustment.closing, shortfall: adjustment.shortfall }
      : row
    groups.get(name).push(balance)
  }
  return Array.from(groups.values(), (rows) =>
    rows.sort((a, b) => a.week - b.week),
  )
}
