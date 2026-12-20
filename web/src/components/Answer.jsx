import React from 'react'

const status = {
  verified: 'Python supplied all figures. The model wrote the summary.',
  fallback: 'Showing Python results because the explanation could not be verified',
  help: 'Capabilities',
}

export default function Answer({ turn }) {
  const { question, answer, plan, verification, context } = turn
  return (
    <div className="turn">
      <strong>{question}</strong>
      <p>{answer}</p>
      {plan && (
        <details>
          <summary>How this was answered</summary>
          {turn.detail_model && turn.model !== turn.detail_model && (
            <p>Planner and writer · {turn.model}<br />Parameter checks · {turn.detail_model}</p>
          )}
          {context?.question !== question && <p>Interpreted as “{context.question}”</p>}
          {plan.map(({ intent, proposed, steps, adjusted }, i) => (
            <div key={i}>
              <b>{intent}</b>
              {adjusted && <p>Proposed {proposed.join(' → ')}. The model refined the selection.</p>}
              <ol>
                {steps.map(({ tool, arguments: args }, j) => (
                  <li key={j}>
                    <code>{tool}</code>
                    {Object.entries(args).map(([key, value]) => (
                      <span key={key}> · {key} {String(value ?? 'group')}</span>
                    ))}
                  </li>
                ))}
              </ol>
            </div>
          ))}
          <small>{status[verification?.status]}</small>
        </details>
      )}
    </div>
  )
}
