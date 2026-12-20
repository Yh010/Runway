import React, { useRef, useState } from 'react'
import { CalendarDays, Layers, MessageCircle } from 'lucide-react'
import AskDialog from './components/AskDialog'
import FundingPlan from './components/FundingPlan'
import CashChart from './components/CashChart'
import { day } from './format'
import { groupBySubsidiary, firstBreachWeek } from './forecast'

export default function Dashboard({ forecast, plan, model }) {
  const dialog = useRef(null)
  const [funded, setFunded] = useState(false)
  const [week, select] = useState(() => firstBreachWeek(forecast))
  const groups = groupBySubsidiary(forecast, funded ? plan.weekly : [])
  const weeks = groups[0]
  const start = new Date(weeks[0].friday + 'T12:00')
  start.setDate(start.getDate() - 4)
  const end = new Date(weeks.at(-1).friday + 'T12:00')
  const period = new Intl.DateTimeFormat('en-US', {
    year: 'numeric', month: 'short', day: 'numeric',
  }).formatRange(start, end)
  return (
    <>
      <header>
        <nav className="row">
          <div className="brand">
            <Layers color="#425bd0" /> Runway <span>Halden Group</span>
          </div>
          <button
            className="primary"
            onClick={() => dialog.current.showModal()}
          >
            <MessageCircle size={17} /> Ask Runway
          </button>
        </nav>
      </header>
      <main>
        <div className="row wrap">
          <h1>Cash forecast</h1>
          <div className="muted inline">
            <CalendarDays size={16} /> {period}
          </div>
        </div>
        <div className="row wrap controls">
          <div className="tabs">
            {['Before funding', 'After funding'].map((label, index) => (
              <button
                key={label}
                aria-pressed={funded === (index === 1)}
                onClick={() => setFunded(index === 1)}
              >
                {label}
              </button>
            ))}
          </div>
          <div className="inline legend">
            <i />
            Friday cash <i />
            Below buffer <i />
            Buffer
          </div>
        </div>
        <label>
          Week {week} · {day(weeks[week - 1].friday)}
          <input
            type="range"
            min="1"
            max={weeks.length}
            value={week}
            onChange={(e) => select(Number(e.target.value))}
          />
        </label>
        <section>
          {groups.map((rows) => (
            <CashChart
              key={rows[0].subsidiary}
              rows={rows}
              week={week}
              select={select}
            />
          ))}
        </section>
        <FundingPlan plan={plan} />
      </main>
      <AskDialog dialog={dialog} model={model} />
    </>
  )
}
