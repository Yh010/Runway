import test from 'node:test'
import assert from 'node:assert/strict'
import { firstBreachWeek, groupBySubsidiary } from '../src/forecast.js'

const rows = [
  { subsidiary: 'US', week: 2, closing: 20, shortfall: 5 },
  { subsidiary: 'UK', week: 1, closing: 9, shortfall: 1 },
  { subsidiary: 'US', week: 1, closing: 43, shortfall: 0 },
]

test('first breach across subsidiaries, or final week when safe', () => {
  assert.equal(firstBreachWeek(rows), 1)
  assert.equal(firstBreachWeek(rows.map(row => ({ ...row, shortfall: 0 }))), 2)
})

test('funded rows join by company and week without mutating the original', () => {
  const updated = { subsidiary: 'US', week: 2, closing: 25, shortfall: 0 }
  const [us, uk] = groupBySubsidiary(rows, [updated])
  assert.deepEqual(us, [rows[2], updated])
  assert.deepEqual(uk, [rows[1]])
  assert.equal(rows[0].closing, 20)
})
