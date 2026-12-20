import React from 'react'
import { money, day } from '../format'

export default function FundingPlan({ plan }) {
  return (
    <>
      <div className="row wrap plan">
        <h2>Funding plan</h2>
        <div className="inline wrap">
          <span>
            Cost <b>{money(plan.cost_usd)}</b>
          </span>
          <span>
            Remaining shortfall{' '}
            <b className={plan.shortfall_usd > 0 ? 'red' : ''}>
              {money(plan.shortfall_usd)}
            </b>
          </span>
        </div>
      </div>
      <div className="table">
        <table>
          <thead>
            <tr>
              {[
                'Date',
                'Subsidiary',
                'Action',
                'Asset or recipient',
                'Arrival',
                'Amount',
                'Cost (USD)',
              ].map((s) => (
                <th key={s}>{s}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {plan.actions.map((a, i) => (
              <tr key={i}>
                <td>{day(a.date)}</td>
                <td>{a.subsidiary}</td>
                <td className="action">{a.action}</td>
                <td>{a.target || '—'}</td>
                <td>{a.arrival_date ? day(a.arrival_date) : '—'}</td>
                <td>{money(a.amount, a.currency)}</td>
                <td>{money(a.cost_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {!plan.actions.length && <p>No funding actions needed.</p>}
      </div>
    </>
  )
}
