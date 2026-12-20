import React, { useState } from 'react'
import { ArrowUp, X } from 'lucide-react'
import Answer from './Answer'
import { askRunway } from '../api'

const suggestions = [
  "What happens if India's payroll moves a week earlier?",
  'Which subsidiary is closest to breaching in week 6?',
  'How much does the plan cost in total?',
]

export default function AskDialog({ dialog, model }) {
  const [input, setInput] = useState('')
  const [history, setHistory] = useState([])
  const [busy, setBusy] = useState(false)
  async function ask(question) {
    if (busy || !question.trim()) return
    setBusy(true)
    setInput('')
    try {
      const result = await askRunway(question, history.at(-1)?.context)
      setHistory(old => [...old.slice(-9), { question, ...result }])
    } catch (e) {
      setHistory(old => [...old.slice(-9), { question, answer: e.message }])
    } finally {
      setBusy(false)
    }
  }
  return (
    <dialog ref={dialog} aria-label="Ask Runway">
      <div className="row">
        <h2>Ask Runway</h2>
        <button aria-label="Close" onClick={() => dialog.current.close()}>
          <X size={18} />
        </button>
      </div>
      <p>
        Ask about the forecast or try a scenario. <br />
        Mode: {model}
      </p>
      {history.length > 0 && (
        <>
          <button disabled={busy} onClick={() => setHistory([])}>Clear conversation</button>
          <div className="conversation" role="log" ref={node => {
            if (node) node.scrollTop = node.scrollHeight
          }}>
            {history.map((turn, index) => <Answer key={index} turn={turn} />)}
          </div>
        </>
      )}
      {!history.length && suggestions.map((s) => (
        <button
          className="question"
          disabled={busy}
          key={s}
          onClick={() => ask(s)}
        >
          {s}
        </button>
      ))}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          ask(input)
        }}
      >
        <input
          aria-label="Question"
          value={input}
          disabled={busy}
          placeholder="Ask a question"
          onChange={(e) => setInput(e.target.value)}
        />
        <button
          className="primary"
          disabled={!input.trim() || busy}
          aria-label="Send"
        >
          <ArrowUp size={20} />
        </button>
      </form>
      <p role="status">{busy ? 'Calculating…' : ''}</p>
    </dialog>
  )
}
