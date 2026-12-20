async function request(url, options) {
  const res = await fetch(url, options)
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw Error(
      body.error || 'Request failed. Check the Python server and retry.',
    )
  }
  return res.json()
}

export function getDashboard() {
  return request('/api/data')
}
export function askRunway(question, context) {
  return request('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, context }),
  })
}
