import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { getDashboard } from './api'
import Dashboard from './Dashboard'
import './styles.css'

function App() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    getDashboard()
      .then(setData)
      .catch((e) => setError(e.message))
  }, [])
  return data ? (
    <Dashboard {...data} />
  ) : (
    <main role="status">{error || 'Loading cash forecast…'}</main>
  )
}
createRoot(document.getElementById('root')).render(<App />)
