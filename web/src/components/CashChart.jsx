import React from 'react'
import { money, day } from '../format'

export default function CashChart({ rows, week, select }) {
  const { subsidiary, currency, buffer } = rows[0]
  const values = rows.map((r) => Number(r.closing))
  const min = Math.min(...values, buffer),
    max = Math.max(...values, buffer)
  // Inset both ends by 10 units and leave room beneath the graph for week labels.
  const spacing = 288 / Math.max(values.length - 1, 1)
  const x = (i) => 10 + spacing * i
  const y = (v) => 145 - (128 * (v - min)) / (max - min || 1)
  const points = values.map((v, i) => x(i) + ',' + y(v)).join(' ')
  const current = rows[week - 1]
  return (
    <article>
      <div className="row">
        <h3>{subsidiary}</h3>
        <small>{currency}</small>
      </div>
      <strong>{money(current.closing, currency)}</strong>
      <div className={current.shortfall > 0 ? 'red' : 'green'}>
        {current.shortfall > 0
          ? money(current.shortfall, currency) + ' short'
          : Number(current.closing) === Number(buffer)
            ? 'At buffer'
            : money(current.closing - buffer, currency) + ' above buffer'}
      </div>
      <svg
        viewBox="0 0 308 185"
        role="img"
        aria-label={
          subsidiary +
          ' Friday cash by week. Select a week with the slider for exact amounts.'
        }
      >
        {[17, 81, 145].map((v) => (
          <path key={v} stroke="#edf0f3" d={'M0 ' + v + 'h308'} />
        ))}
        <path
          d={'M0 ' + y(buffer) + 'h308'}
          stroke="#ae702c"
          strokeDasharray="5 4"
          strokeWidth="1.5"
        />
        <polyline
          points={points}
          fill="none"
          stroke="#354fc3"
          strokeWidth="2.5"
          strokeLinejoin="round"
        />
        <path
          d={'M' + x(week - 1) + ' 7v147'}
          stroke="#8292aa"
          strokeDasharray="2 3"
        />
        {values.map((v, i) => (
          <g key={i}>
            <circle
              cx={x(i)}
              cy={y(v)}
              r={week === i + 1 ? 6 : 4}
              stroke="white"
              strokeWidth="1.5"
              fill={rows[i].shortfall > 0 ? '#d64638' : '#354fc3'}
            />
            {i % 3 === 0 && (
              <text
                x={x(i)}
                y="177"
                textAnchor="middle"
                fontSize="11"
                fill="#53617a"
              >
                W{i + 1}
              </text>
            )}
            <rect
              x={x(i) - spacing / 2}
              width={spacing}
              height="185"
              fill="transparent"
              onClick={() => select(i + 1)}
              style={{ cursor: 'pointer' }}
            >
              <title>
                {day(rows[i].friday)} · {money(v, currency)}
              </title>
            </rect>
          </g>
        ))}
      </svg>
      <div className="row muted">
        Minimum buffer <b>{money(buffer, currency, true)}</b>
      </div>
    </article>
  )
}
